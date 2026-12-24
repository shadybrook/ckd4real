#include "iridium.h"

#include "board.h"

static void tx(const char *s) { board_sat_write((const uint8_t *)s, strlen(s)); }

static void go(iridium_t *s, ird_step_t st, uint32_t now) {
    s->step = st;
    s->clear_zero = false;
    s->ix_have = false;
    s->t_step = now;
    s->ln = 0;
}

void iridium_init(iridium_t *s) { memset(s, 0, sizeof *s); }

bool iridium_busy(const iridium_t *s) { return s->step != IRD_OFF; }

bool iridium_send(iridium_t *s, const uint8_t *mo, uint8_t n, uint32_t now) {
    if (s->step != IRD_OFF || n > sizeof s->mo) return false;
    memcpy(s->mo, mo, n);
    s->mo_len = n;
    s->mo_sent = false;
    s->attempts = 0;
    s->mt_queued = 0;
    s->t_session = now;
    s->sessions++;
    board_sat_power(true);
    go(s, IRD_WARMUP, now);
    return true;
}

static void finish(iridium_t *s, bool ok, uint32_t now) {
    board_sat_power(false);   /* the board layer drives PA9 low first (no back-feed via the 1k) */
    if (!ok) s->failures++;
    go(s, IRD_OFF, now);
}

static void start_wb(iridium_t *s, uint32_t now) {
    char cmd[20] = "AT+SBDWB=";
    int n = s->mo_len, i = 9;
    if (n >= 10) cmd[i++] = (char)('0' + n / 10);
    cmd[i++] = (char)('0' + n % 10);
    cmd[i++] = '\r';
    cmd[i] = 0;
    tx(cmd);
    go(s, IRD_WB, now);
}

static int parse_int(const char **p) {
    while (**p == ' ' || **p == ',') (*p)++;
    int v = 0, sign = 1;
    if (**p == '-') { sign = -1; (*p)++; }
    while (**p >= '0' && **p <= '9') v = v * 10 + (*(*p)++ - '0');
    return sign * v;
}

static void on_line(iridium_t *s, const char *l, uint32_t now) {
    switch (s->step) {
    case IRD_K0:
        if (!strcmp(l, "OK")) start_wb(s, now);
        break;
    case IRD_WB:
        if (!strcmp(l, "READY")) {
            uint16_t sum = 0;
            for (int i = 0; i < s->mo_len; i++) sum = (uint16_t)(sum + s->mo[i]);
            uint8_t ck[2] = {(uint8_t)(sum >> 8), (uint8_t)sum};   /* big-endian 2-byte sum */
            board_sat_write(s->mo, s->mo_len);
            board_sat_write(ck, 2);
            go(s, IRD_WB_RESULT, now);
        }
        break;
    case IRD_WB_RESULT:   /* "0" ok, then "OK"; 1 timeout, 2 bad checksum, 3 bad size */
        if (l[0] >= '1' && l[0] <= '3' && l[1] == 0) { finish(s, false, now); }
        else if (!strcmp(l, "OK")) { tx("AT+SBDIX\r"); go(s, IRD_IX, now); }
        break;
    case IRD_IX:
        if (!memcmp(l, "+SBDIX:", 7)) {
            const char *p = l + 7;
            int mo_st = parse_int(&p); parse_int(&p);   /* MOMSN */
            s->ix_mt_st = parse_int(&p); parse_int(&p);   /* MTMSN */
            s->ix_mt_len = parse_int(&p);
            s->mt_queued = parse_int(&p);
            s->last_mo_status = mo_st;
            if (mo_st <= 4 && !s->mo_sent) { s->mo_sent = true; s->mo_ok++; }
            s->ix_have = true;
        } else if (!strcmp(l, "OK") && s->ix_have) {
            s->ix_have = false;
            if (s->ix_mt_st == 1 && s->ix_mt_len > 0 && s->ix_mt_len <= IRD_MAX_MT) {
                tx("AT+SBDRB\r");
                go(s, IRD_RB, now);
                s->rb_n = 0;
                s->rb_want = 0;
            } else if (!s->mo_sent && ++s->attempts < IRD_MAX_ATTEMPTS) {
                s->t_step = now;
                s->ln = 0xFF;       /* wait 20 s, then SBDIX again (poll) */
            } else if (s->mo_sent && s->mt_queued > 0) {
                tx("AT+SBDD0\r");   /* clear MO so the next SBDIX only checks the mailbox */
                go(s, IRD_CLEAR, now);
            } else {
                finish(s, s->mo_sent, now);
            }
        }
        break;
    case IRD_CLEAR:   /* SBDD0 answers "0" then "OK"; an earlier OK (from SBDRB) is not ours */
        if (!strcmp(l, "0")) s->clear_zero = true;
        else if (!strcmp(l, "OK") && s->clear_zero) { tx("AT+SBDIX\r"); go(s, IRD_IX, now); }
        break;
    default:
        break;
    }
}

static void rb_byte(iridium_t *s, uint8_t b, uint32_t now) {
    /* the CR/LF that ended the previous OK may still be queued; the length's high byte is 0 (<= 64) */
    if (s->rb_n == 0 && (b == '\r' || b == '\n')) return;
    s->rb[s->rb_n++] = b;
    if (s->rb_n == 2) {
        s->rb_want = (uint16_t)((s->rb[0] << 8) | s->rb[1]);
        if (s->rb_want > IRD_MAX_MT) { finish(s, false, now); return; }
    }
    if (s->rb_n >= 2 && s->rb_n == s->rb_want + 4) {
        uint16_t sum = 0;
        for (int i = 0; i < s->rb_want; i++) sum = (uint16_t)(sum + s->rb[2 + i]);
        uint16_t ck = (uint16_t)((s->rb[2 + s->rb_want] << 8) | s->rb[3 + s->rb_want]);
        if (sum == ck) {
            memcpy(s->mt, s->rb + 2, s->rb_want);
            s->mt_len = (uint8_t)s->rb_want;
            s->mt_ready = true;
        }
        if (s->mt_queued > 0) { tx("AT+SBDD0\r"); go(s, IRD_CLEAR, now); }
        else go(s, IRD_DONE, now);   /* wait for the trailing OK, then power down */
    }
}

void iridium_poll(iridium_t *s, uint32_t now) {
    if (s->step == IRD_OFF) return;
    if (now - s->t_session > IRD_SESSION_MAX_MS) { finish(s, s->mo_sent, now); return; }
    int c;
    while ((c = board_sat_getc()) >= 0) {
        if (s->step == IRD_RB) { rb_byte(s, (uint8_t)c, now); continue; }
        if (s->ln == 0xFF) continue;
        if (c == '\r' || c == '\n') {
            if (s->ln) { s->line[s->ln] = 0; s->ln = 0; on_line(s, s->line, now); }
            if (s->step == IRD_OFF) return;
            continue;
        }
        if (s->ln < sizeof s->line - 1) s->line[s->ln++] = (char)c;
    }
    uint32_t dt = now - s->t_step;
    switch (s->step) {
    case IRD_WARMUP:
        if (dt >= IRD_WARMUP_MS) { tx("AT&K0\r"); go(s, IRD_K0, now); }
        break;
    case IRD_IX:
        if (s->ln == 0xFF) { if (dt >= 20000u) { tx("AT+SBDIX\r"); go(s, IRD_IX, now); } }
        else if (dt >= IRD_SBDIX_TIMEOUT_MS) finish(s, s->mo_sent, now);
        break;
    case IRD_DONE:
        if (dt >= 500u) finish(s, true, now);
        break;
    default:
        if (dt >= IRD_STEP_TIMEOUT_MS) finish(s, s->mo_sent, now);
        break;
    }
}
