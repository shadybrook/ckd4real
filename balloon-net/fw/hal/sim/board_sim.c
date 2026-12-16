#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../../src/atmos.h"
#include "../../src/board.h"
#include "../../src/mesh.h"
#include "sim.h"

sim_t SIM;

#define G 9.80665
#define RU 8.314462
#define M_AIR 0.0289647
#define M_H2 0.0020159

/* ------------------------------------------------------------------ byte rings */
typedef struct { uint8_t b[4096]; uint32_t h, t; } ring_t;
static ring_t gnss_rx, sat_rx;
static void rput(ring_t *r, const uint8_t *d, size_t n) { while (n--) r->b[r->h++ % sizeof r->b] = *d++; }
static int rget(ring_t *r) { return r->t == r->h ? -1 : r->b[r->t++ % sizeof r->b]; }

static uint32_t rng = 12345;

void sim_reset_tier_h(void) {
    memset(&SIM, 0, sizeof SIM);
    memset(&gnss_rx, 0, sizeof gnss_rx);
    memset(&sat_rx, 0, sizeof sat_rx);
    SIM.lat = 19.10; SIM.lon = 72.88; SIM.z = 10.0;
    SIM.v_max = 14.1; SIM.m_env = 0.618; SIM.m_pay = 0.230; SIM.ballast_g = 300.0;
    double free_lift = 0.126;
    SIM.n_mol = (SIM.m_env + SIM.m_pay + SIM.ballast_g / 1000.0 + free_lift) / (M_AIR - M_H2);
    SIM.u0 = 4.0; SIM.du_dz = 0.0004; SIM.v0 = 0.3;
    SIM.dT_day = 4.0; SIM.dT_night = -4.0; SIM.leak_per_h = 0.0035;
    SIM.pocket_true_g = 0.62; SIM.bias = 1.0;
    SIM.vbat_mv = 3900; SIM.vsol_mv = 0;
    SIM.unix0 = 1768435200u;   /* 2026-01-15 00:00 UTC = 05:30 IST; launch shortly after */
    SIM.gnss_on = true;
    SIM.gnss_hot = true;
    SIM.ma_mcu_run = 3.5; SIM.ma_mcu_sleep = 1.5; SIM.ma_mcu_stop2 = 0.002;   /* STM32WL at 48 MHz */
    SIM.ma_gnss = 12.0;                                                        /* u-blox M10, continuous tracking */
    SIM.ma_rx = 4.6; SIM.ma_tx = 118.0;                                        /* SX126x LoRa 125 kHz, +22 dBm */
}

const uint8_t *sim_key(void) {
    static uint8_t k[32];
    for (int i = 0; i < 32; i++) k[i] = (uint8_t)(i * 7 + 1);
    return k;
}

double sim_local_hour(void) {
    double h = fmod((SIM.unix0 + SIM.ms / 1000.0) / 3600.0 + SIM.lon / 15.0, 24.0);
    return h < 0 ? h + 24 : h;
}

/* ------------------------------------------------------------------ GNSS output */
static void nmea(const char *body) {
    uint8_t ck = 0;
    for (const char *p = body; *p; p++) ck ^= (uint8_t)*p;
    char line[128];
    int n = snprintf(line, sizeof line, "$%s*%02X\r\n", body, ck);
    rput(&gnss_rx, (const uint8_t *)line, (size_t)n);
}

static void gnss_emit(void) {
    if (!SIM.gnss_on) return;
    /* V_BCKP is kept: a hot start after < 4 h off takes ~2 s, a cold one ~30 s */
    if (!SIM.gnss_hot) {
        uint32_t need = SIM.gnss_on_ms - SIM.gnss_off_ms < 4u * 3600000u ? 2000u : 30000u;
        SIM.gnss_hot = SIM.ms - SIM.gnss_on_ms >= need;
    }
    uint32_t t = SIM.unix0 + SIM.ms / 1000u;
    unsigned hh = (t / 3600) % 24, mm = (t / 60) % 60, ss = t % 60;
    /* civil date from days since 1970 (Hinnant) */
    int z = (int)(t / 86400) + 719468, era = z / 146097;
    unsigned doe = (unsigned)(z - era * 146097), yoe = (doe - doe / 1460 + doe / 36524 - doe / 146096) / 365;
    int y = (int)yoe + era * 400;
    unsigned doy = doe - (365 * yoe + yoe / 4 - yoe / 100), mp = (5 * doy + 2) / 153;
    unsigned d = doy - (153 * mp + 2) / 5 + 1, m = mp < 10 ? mp + 3 : mp - 9;
    y += m <= 2;
    double la = fabs(SIM.lat), lo = fabs(SIM.lon);
    char b[120];
    if (SIM.gnss_fail || !SIM.gnss_hot) {
        snprintf(b, sizeof b, "GNGGA,%02u%02u%02u.00,,,,,0,00,,,M,,M,,", hh, mm, ss);
        nmea(b);
        return;
    }
    snprintf(b, sizeof b, "GNGGA,%02u%02u%02u.00,%02d%08.5f,%c,%03d%08.5f,%c,1,10,0.9,%.1f,M,0.0,M,,",
             hh, mm, ss, (int)la, (la - (int)la) * 60, SIM.lat >= 0 ? 'N' : 'S',
             (int)lo, (lo - (int)lo) * 60, SIM.lon >= 0 ? 'E' : 'W', SIM.z);
    nmea(b);
    snprintf(b, sizeof b, "GNRMC,%02u%02u%02u.00,A,%02d%08.5f,%c,%03d%08.5f,%c,0.0,0.0,%02u%02u%02d,,,A",
             hh, mm, ss, (int)la, (la - (int)la) * 60, SIM.lat >= 0 ? 'N' : 'S',
             (int)lo, (lo - (int)lo) * 60, SIM.lon >= 0 ? 'E' : 'W', d, m, y % 100);
    nmea(b);
}

/* ------------------------------------------------------------------ balloon physics, 1 s steps */
static int motor_dir[3];

static void physics_1s(void) {
    const double dt = 1.0;
    float pf, Tf;
    atmos_state((float)SIM.z, &pf, &Tf);
    double p = pf, Ta = Tf, rho = p * M_AIR / (RU * Ta);
    double h = sim_local_hour();
    /* doser: one pocket every 2.5 s of forward rotation */
    if (motor_dir[MOTOR_DOSER] > 0 && !SIM.jammed) {
        SIM.rotor_s += dt;
        if (SIM.rotor_s >= 2.5) {
            SIM.rotor_s -= 2.5;
            SIM.pulses++;
            double left = SIM.ballast_g, fill = left / 15.0 < 1 ? left / 15.0 : 1;
            double dm = SIM.bridged ? 0 : SIM.pocket_true_g * SIM.bias * fill;
            if (dm > left) dm = left;
            SIM.ballast_g -= dm;
            SIM.sand_dropped_g += dm;
        }
    }
    /* valve rotor angle is integrated every 10 ms in sim_advance(); open fraction peaks at 60 deg */
    double open = 1.0 - fabs(SIM.valve_deg - 60.0) / 36.0;
    if (open < 0) open = 0;
    /* cut-downs: 3 s of burn releases the envelope */
    for (int k = 1; k <= 2; k++) if (SIM.cut_on_s[k] >= 3.0) SIM.released = true;

    if (SIM.landed) return;
    double u = SIM.u0 + SIM.du_dz * SIM.z, v = SIM.v0;
    if (SIM.released) {   /* payload under a parachute: ~5 m/s at sea level */
        SIM.w = -5.0 * sqrt(1.225 / rho);
    } else {
        double day = (h > 6.5 && h < 18.0) ? SIM.dT_day : SIM.dT_night;
        if (SIM.z < 3000) day = 0;
        SIM.dT += (day - SIM.dT) * (dt / 1200.0);
        double Tg = Ta + SIM.dT;
        double V = SIM.n_mol * RU * Tg / p;
        if (V > SIM.v_max) { SIM.n_mol = SIM.v_max * p / (RU * Tg); V = SIM.v_max; }
        if (open > 0 && SIM.z > 1000) {   /* orifice: Cd 0.6, 196 mm^2, dp from the gas column */
            double rho_g = p * M_H2 / (RU * Tg);
            double a_edge = cbrt(SIM.v_max * 6 * sqrt(2.0)), hcol = 0.816 * a_edge * cbrt(V / SIM.v_max);
            double dp = (rho - rho_g) * G * hcol;
            double mdot = 0.6 * 196e-6 * open * sqrt(2 * dp * rho_g);
            SIM.n_mol -= mdot * dt / M_H2;
            SIM.valve_open_s += dt * open;
        }
        double m = SIM.m_env + SIM.m_pay + SIM.ballast_g / 1000.0 + SIM.n_mol * M_H2;
        double F = rho * V * G - m * G;
        double r = cbrt(3 * V / (4 * M_PI)), A = M_PI * r * r;
        SIM.w = (F >= 0 ? 1 : -1) * sqrt(2 * fabs(F) / (rho * 0.5 * A));
        if (SIM.z > 3000) SIM.n_mol *= 1 - SIM.leak_per_h * dt / 3600.0;
    }
    SIM.z += SIM.w * dt;
    if (SIM.z <= 10.0 && (SIM.released || SIM.w < 0) && SIM.ms > 600000u) { SIM.z = 10.0; SIM.w = 0; SIM.landed = true; }
    if (SIM.z < 10.0) SIM.z = 10.0;
    SIM.lat += v * dt / 111195.0;
    SIM.lon += u * dt / (111195.0 * cos(SIM.lat * M_PI / 180.0));
}

/* ------------------------------------------------------------------ RockBLOCK emulator */
static char at[64];
static int at_n;
static int wb_expect = -1, wb_got;
static uint8_t wb[64];
static uint32_t sbdix_due;
static void sat_say(const char *s) { rput(&sat_rx, (const uint8_t *)s, strlen(s)); }

static void sat_line(const char *l) {
    if (!strcmp(l, "AT&K0")) sat_say("\r\nOK\r\n");
    else if (!strncmp(l, "AT+SBDWB=", 9)) { wb_expect = atoi(l + 9); wb_got = 0; sat_say("READY\r\n"); }
    else if (!strcmp(l, "AT+SBDIX")) sbdix_due = SIM.ms + 2000u;
    else if (!strcmp(l, "AT+SBDD0")) sat_say("0\r\n\r\nOK\r\n");
    else if (!strcmp(l, "AT+SBDRB")) {
        uint8_t b[70];
        int n = SIM.mt_len;
        uint16_t sum = 0;
        b[0] = (uint8_t)(n >> 8); b[1] = (uint8_t)n;
        for (int i = 0; i < n; i++) { b[2 + i] = SIM.mt[i]; sum = (uint16_t)(sum + SIM.mt[i]); }
        b[2 + n] = (uint8_t)(sum >> 8); b[3 + n] = (uint8_t)sum;
        rput(&sat_rx, b, (size_t)n + 4);
        sat_say("\r\nOK\r\n");
        SIM.mt_len = 0;
    }
}

static void sat_tick(void) {
    if (sbdix_due && SIM.ms >= sbdix_due) {
        sbdix_due = 0;
        SIM.sbdix_count++;
        char b[80];
        int mo = SIM.sat_fail ? 32 : 0;
        if (!SIM.sat_fail) SIM.mo_count++;
        snprintf(b, sizeof b, "\r\n+SBDIX: %d, %d, %d, %d, %d, %d\r\n\r\nOK\r\n", mo, SIM.mo_count,
                 SIM.mt_len ? 1 : 0, SIM.mt_len ? 7 : 0, SIM.mt_len, 0);
        sat_say(b);
    }
}

/* ------------------------------------------------------------------ the clock */
void sim_advance(uint32_t ms) {
    uint32_t end = SIM.ms + ms;
    while (SIM.ms < end) {
        uint32_t step = 10u - SIM.ms % 10u;
        if (SIM.ms + step > end) step = end - SIM.ms;
        SIM.ms += step;
        {   /* energy: GNSS and the radio's receiver; MCU and TX are charged in board_idle / board_radio_send */
            double h = sim_local_hour(), dt = step / 1000.0, k = 3.3 * dt;   /* mA * V * s = mJ */
            bool night = !(h > 6.5 && h < 18.0);
            double g = SIM.gnss_on ? SIM.ma_gnss * k : 0, r = SIM.ma_rx * (SIM.radio_night ? 50.0 / 340.0 : 1.0) * k;
            SIM.e_gnss += g; SIM.e_rx += r;
            if (night) { SIM.en_gnss += g; SIM.en_rx += r; SIM.night_s += dt; }
        }
        if (!SIM.valve_stuck) SIM.valve_deg += motor_dir[MOTOR_VALVE] * 0.2 * step;   /* 200 deg/s */
        if (SIM.valve_deg < 0) SIM.valve_deg = 0;
        if (SIM.ms % 1000u == 0) {
            for (int k = 1; k <= 2; k++) if (SIM.cut_on_s[k] > 0) SIM.cut_on_s[k] += 1.0;
            physics_1s();
            gnss_emit();
            sat_tick();
        }
    }
}

/* ------------------------------------------------------------------ board.h */
uint32_t board_millis(void) { return SIM.ms; }
void board_watchdog_kick(void) { sim_advance(1); }   /* lets blocking self-tests see time pass */
void board_drv_sleep(bool sleep) { (void)sleep; }
void board_motor(int motor, int dir) { motor_dir[motor] = dir; }
uint32_t board_doser_pulses(void) { return SIM.pulses; }
bool board_valve_closed(void) { return SIM.valve_deg < 5.0; }
void board_cutdown(int which, bool on) {
    if (on && SIM.cut_on_s[which] == 0) SIM.cut_on_s[which] = 0.001;
    if (!on && SIM.cut_on_s[which] < 3.0) SIM.cut_on_s[which] = 0;
}
void board_gnss_power(bool on) {
    if (on == SIM.gnss_on) return;
    if (on) { SIM.gnss_on_ms = SIM.ms; SIM.gnss_hot = false; }
    else SIM.gnss_off_ms = SIM.ms;
    SIM.gnss_on = on;
}

static bool sim_night(void) { double h = sim_local_hour(); return !(h > 6.5 && h < 18.0); }

void board_idle(uint32_t ms, bool deep) {
    double k = 3.3 / 1000.0;
    double e = (SIM.ma_mcu_run * 1.0 + (deep ? SIM.ma_mcu_stop2 : SIM.ma_mcu_sleep) * ms) * k;   /* ~1 ms awake a tick */
    SIM.e_mcu += e;
    if (sim_night()) SIM.en_mcu += e;
    SIM.idle_ms += ms;
    if (deep) SIM.deep_ms += ms;
    sim_advance(ms);
}

void board_radio_mode(bool night) { SIM.radio_night = night; }
void board_gnss_write(const uint8_t *d, size_t n) { (void)d; (void)n; }
int board_gnss_getc(void) { return rget(&gnss_rx); }
void board_sat_power(bool on) { SIM.sat_on = on; if (on) SIM.sat_on_ms = SIM.ms; at_n = 0; wb_expect = -1; }
void board_sat_write(const uint8_t *d, size_t n) {
    if (!SIM.sat_on || SIM.ms - SIM.sat_on_ms < 10000u) return;   /* supercap still charging: deaf */
    for (size_t i = 0; i < n; i++) {
        if (wb_expect >= 0) {
            wb[wb_got++] = d[i];
            if (wb_got == wb_expect + 2) {
                uint16_t sum = 0;
                for (int k = 0; k < wb_expect; k++) sum = (uint16_t)(sum + wb[k]);
                bool ok = ((wb[wb_expect] << 8) | wb[wb_expect + 1]) == sum;
                if (ok) { memcpy(SIM.last_mo, wb, (size_t)wb_expect); SIM.last_mo_len = wb_expect; }
                sat_say(ok ? "0\r\n\r\nOK\r\n" : "2\r\n\r\nOK\r\n");
                wb_expect = -1;
            }
            continue;
        }
        if (d[i] == '\r') { at[at_n] = 0; sat_line(at); at_n = 0; }
        else if (at_n < (int)sizeof at - 1) at[at_n++] = (char)d[i];
    }
}
int board_sat_getc(void) { return SIM.sat_on ? rget(&sat_rx) : -1; }
uint16_t board_vbat_mv(void) { return SIM.vbat_mv; }
uint16_t board_vsol_mv(void) { return SIM.vsol_mv; }
int8_t board_temp_c(void) { return -20; }
bool board_radio_send(const uint8_t *d, size_t n) {
    SIM.radio_tx++;
    {
        double e = SIM.ma_tx * 3.3 * lora_toa_ms(n, SIM.radio_night ? PREAMBLE_NIGHT : PREAMBLE_DAY) / 1000.0;
        SIM.e_tx += e;
        if (sim_night()) SIM.en_tx += e;
    }
    memcpy(SIM.last_tx, d, n < 64 ? n : 64);
    SIM.last_tx_len = (int)n;
    return true;
}
int board_radio_recv(uint8_t *d, size_t max, int16_t *rssi) {
    if (!SIM.rx_len || (size_t)SIM.rx_len > max) return 0;
    int n = SIM.rx_len;
    memcpy(d, SIM.rx, (size_t)n);
    SIM.rx_len = 0;
    *rssi = -110;
    return n;
}
bool board_log_append(const uint8_t *d, size_t n) { (void)d; (void)n; SIM.log_records++; return true; }
void board_hmac_key(uint8_t key[32]) { memcpy(key, sim_key(), 32); }
uint16_t board_id(void) { return 0x0101; }
uint32_t board_random(void) { rng ^= rng << 13; rng ^= rng >> 17; rng ^= rng << 5; return rng; }
