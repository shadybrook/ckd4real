#include "gnss.h"

void gnss_init(gnss_t *g) { memset(g, 0, sizeof *g); }

uint32_t days_from_civil(int y, unsigned m, unsigned d) {   /* H. Hinnant's algorithm */
    y -= m <= 2;
    const int era = (y >= 0 ? y : y - 399) / 400;
    const unsigned yoe = (unsigned)(y - era * 400);
    const unsigned doy = (153 * (m + (m > 2 ? (unsigned)-3 : 9)) + 2) / 5 + d - 1;
    const unsigned doe = yoe * 365 + yoe / 4 - yoe / 100 + doy;
    return (uint32_t)(era * 146097 + (int)doe - 719468);
}

static int hexv(char c) {
    if (c >= '0' && c <= '9') return c - '0';
    if (c >= 'A' && c <= 'F') return c - 'A' + 10;
    return -1;
}

/* split in place on commas; returns the field count */
static int split(char *s, char **f, int max) {
    int n = 0;
    f[n++] = s;
    for (; *s && n < max; s++)
        if (*s == ',') { *s = 0; f[n++] = s + 1; }
    return n;
}

static float atof_simple(const char *s) {
    float v = 0, sign = 1, scale = 0;
    if (*s == '-') { sign = -1; s++; }
    for (; *s; s++) {
        if (*s == '.') { scale = 1; continue; }
        if (*s < '0' || *s > '9') break;
        v = v * 10 + (float)(*s - '0');
        if (scale > 0) scale *= 10;
    }
    return sign * (scale > 0 ? v / scale : v);
}

static int atoi2(const char *s) { return (s[0] - '0') * 10 + (s[1] - '0'); }

/* ddmm.mmmm + hemisphere -> degrees. Integer degrees and float minutes keep float precision. */
static float coord(const char *v, const char *hemi, int deg_digits) {
    if (!*v) return 0;
    int deg = 0;
    for (int i = 0; i < deg_digits; i++) deg = deg * 10 + (v[i] - '0');
    float d = (float)deg + atof_simple(v + deg_digits) / 60.0f;
    return (*hemi == 'S' || *hemi == 'W') ? -d : d;
}

static uint32_t tod_s(const char *t) { return (uint32_t)(atoi2(t) * 3600 + atoi2(t + 2) * 60 + atoi2(t + 4)); }

static bool parse(gnss_t *g, char *s, uint32_t now_ms) {
    /* checksum */
    char *star = s;
    while (*star && *star != '*') star++;
    if (*star != '*' || hexv(star[1]) < 0 || hexv(star[2]) < 0) return false;
    uint8_t ck = 0;
    for (char *p = s + 1; p < star; p++) ck ^= (uint8_t)*p;
    if (ck != (uint8_t)(hexv(star[1]) * 16 + hexv(star[2]))) return false;
    *star = 0;
    char *f[20];
    int n = split(s, f, 20);
    if (strlen(f[0]) < 6) return false;
    const char *type = f[0] + 3;   /* $GNGGA, $GPGGA, $BDGGA ... */
    if (!memcmp(type, "RMC", 3) && n >= 10) {
        if (strlen(f[9]) == 6) {
            g->date_days = days_from_civil(2000 + atoi2(f[9] + 4), (unsigned)atoi2(f[9] + 2), (unsigned)atoi2(f[9]));
            if (strlen(f[1]) >= 6) { g->clock_unix = g->date_days * 86400u + tod_s(f[1]); g->clock_ms = now_ms; }
            if (strlen(f[1]) >= 6 && !g->fix.unix) g->fix.unix = g->clock_unix;
        }
        return false;
    }
    if (!memcmp(type, "GGA", 3) && n >= 10) {
        int q = f[6][0] ? f[6][0] - '0' : 0;
        /* no fix: keep the last one (its age decides whether it still counts) */
        if (q <= 0 || !f[2][0] || !f[4][0] || !f[9][0]) { g->fix.locked = false; return false; }
        g->fix.valid = true;
        g->fix.locked = true;
        g->fix.lat = coord(f[2], f[3], 2);
        g->fix.lon = coord(f[4], f[5], 3);
        g->fix.alt_m = atof_simple(f[9]);
        g->fix.sats = (uint8_t)atof_simple(f[7]);
        g->fix.fix_ms = now_ms;
        if (g->date_days && strlen(f[1]) >= 6) {
            uint32_t t = g->date_days * 86400u + tod_s(f[1]);
            if (g->fix.unix && t + 43200u < g->fix.unix) t += 86400u;   /* midnight roll before the next RMC */
            g->fix.unix = t;
            g->clock_unix = t;
            g->clock_ms = now_ms;
        }
        if (g->have_last) {
            float dt = (float)(now_ms - g->last_alt_ms) / 1000.0f;
            if (dt > 0.5f) {
                float vz = (g->fix.alt_m - g->last_alt) / dt;
                g->fix.vz_mps += (vz - g->fix.vz_mps) * CLAMP(dt / 60.0f, 0.0f, 1.0f);   /* ~1 min smoothing */
            }
        }
        g->last_alt = g->fix.alt_m;
        g->last_alt_ms = now_ms;
        g->have_last = true;
        return true;
    }
    return false;
}

bool gnss_feed(gnss_t *g, char c, uint32_t now_ms) {
    if (c == '$') { g->n = 0; }
    if (c == '\r') return false;
    if (c == '\n') {
        g->line[g->n] = 0;
        bool r = g->n > 6 && g->line[0] == '$' && parse(g, g->line, now_ms);
        g->n = 0;
        return r;
    }
    if (g->n < sizeof g->line - 1) g->line[g->n++] = c;
    else g->n = 0;   /* overlong line: drop it */
    return false;
}

size_t gnss_airborne_cmd(bool ublox, uint8_t *out) {
    if (!ublox) {
        /* CASIC (AT6558 in the ATGM336H): $PCAS11,<mode>; 5 = airborne <1 g. UNVERIFIED: $PCAS11 is not in
         * the public CASIC protocol v3.6. Tier L floats at 12 km, inside the default model's limits, and an
         * unknown sentence is ignored, so a wrong guess costs nothing. Check the module's reply on the bench. */
        const char *body = "PCAS11,5";
        uint8_t ck = 0;
        size_t n = 0;
        out[n++] = '$';
        for (const char *p = body; *p; p++) { out[n++] = (uint8_t)*p; ck ^= (uint8_t)*p; }
        static const char hx[] = "0123456789ABCDEF";
        out[n++] = '*'; out[n++] = (uint8_t)hx[ck >> 4]; out[n++] = (uint8_t)hx[ck & 15];
        out[n++] = '\r'; out[n++] = '\n';
        return n;
    }
    /* UBX-CFG-VALSET (0x06 0x8A): version 0, layers = RAM, 2 reserved, key CFG-NAVSPG-DYNMODEL 0x20110021
     * (little-endian), value 6 = airborne <1 g (7 = <2 g, 8 = <4 g). Expect UBX-ACK-ACK (05 01) back. */
    static const uint8_t body[] = {0x06, 0x8A, 9, 0, 0x00, 0x01, 0x00, 0x00, 0x21, 0x00, 0x11, 0x20, 6};
    uint8_t a = 0, b = 0;
    size_t n = 0;
    out[n++] = 0xB5; out[n++] = 0x62;
    for (size_t i = 0; i < sizeof body; i++) { out[n++] = body[i]; a += body[i]; b += a; }
    out[n++] = a; out[n++] = b;
    return n;
}
