/* Closed-loop flight: the real flight code (src/) flies the simulated board (hal/sim/) for days.
 * Tier H from Mumbai on an eastward wind: launch, climb through airline levels, hold 16-21 km
 * day and night with valve + sand, cross India and cut down 250 km out over the Bay of Bengal.
 * Tier S: the same, plus Iridium reports every 15/30 min and a ground command mid-flight. */
#include <math.h>
#include <stdio.h>
#include <string.h>

#include "../hal/sim/sim.h"
#include "../src/board.h"
#include "../src/flight.h"

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static app_t app;

typedef struct {
    double t_float_h, t_end_h, z_max, min_after_float, in_band_frac, hours_below_floor;
    double sand_true_end, sand_est_end;
    double night_mw, night_mcu_mw, night_gnss_mw, night_rx_mw, night_tx_mw, deep_frac, gnss_on_frac;
} result_t;

static result_t fly(const profile_t *p, double hours, bool tier_s, bool save) {
    result_t r = {0};
    r.t_float_h = -1;
    r.min_after_float = 1e9;
    sim_reset_tier_h();
    if (tier_s) { SIM.m_pay = 0.331; SIM.v_max = 14.6; }
    app_init(&app, p);
    app.pwr.enabled = save;
    CHECK(app_preflight(&app), "%s preflight", p->name);
    long in_band = 0, samples = 0, below = 0;
    bool command_sent = false;
    FILE *csv = save ? fopen(tier_s ? "fw/build/flight_tier_s.csv" : "fw/build/flight_tier_h.csv", "w") : NULL;
    if (csv) fprintf(csv, "hour,z_m,vz,lat,lon,sand_true_g,sand_est_g,sand_q05_g,state,valve_open_s\n");
    uint32_t next_sample = 0;
    while (SIM.ms < hours * 3600e3) {
        board_idle(app_tick(&app), app.pwr.deep_ok);   /* the same loop as main_stm32wl.c */
        if (SIM.ms < next_sample) continue;
        uint32_t ms = next_sample;
        next_sample += 60000u;
        double h = ms / 3600e3;
        if (app.st == ST_FLOAT && r.t_float_h < 0) r.t_float_h = h;
        if (SIM.z > r.z_max) r.z_max = SIM.z;
        if (r.t_float_h >= 0 && h > r.t_float_h + 1 && (app.st == ST_FLOAT)) {
            samples++;
            in_band += SIM.z > 16000 && SIM.z < 21000;
            below += SIM.z < 15500;
            if (SIM.z < r.min_after_float) r.min_after_float = SIM.z;
        }
        if (csv && ms % 600000u == 0) {
            sand_summary_t s = sand_summary(&app.sand);
            fprintf(csv, "%.2f,%.0f,%.2f,%.4f,%.4f,%.1f,%.1f,%.1f,%d,%.0f\n", h, SIM.z, SIM.w, SIM.lat, SIM.lon,
                    SIM.ballast_g, s.mean, s.q05, app.st, SIM.valve_open_s);
        }
        if (tier_s && !command_sent && h > 10) {   /* the ground queues a new band */
            cmd_t c = {CMD_SET_BAND, 1, 0x0101, {170, 185, 10}, 3};
            SIM.mt_len = (int)cmd_encode(&c, sim_key(), SIM.mt);
            command_sent = true;
        }
        if (app.st == ST_LANDED || (SIM.landed && app.st >= ST_DESCENT)) { r.t_end_h = h; break; }
        r.t_end_h = h;
    }
    if (csv) fclose(csv);
    r.in_band_frac = samples ? (double)in_band / samples : 0;
    r.hours_below_floor = below / 60.0;
    r.sand_true_end = SIM.ballast_g;
    r.sand_est_end = sand_summary(&app.sand).mean;
    double ns = SIM.night_s > 0 ? SIM.night_s : 1;   /* mJ / s = mW */
    r.night_mcu_mw = SIM.en_mcu / ns; r.night_gnss_mw = SIM.en_gnss / ns;
    r.night_rx_mw = SIM.en_rx / ns; r.night_tx_mw = SIM.en_tx / ns;
    r.night_mw = r.night_mcu_mw + r.night_gnss_mw + r.night_rx_mw + r.night_tx_mw;
    r.deep_frac = SIM.idle_ms ? (double)SIM.deep_ms / SIM.idle_ms : 0;
    r.gnss_on_frac = SIM.ms ? app.pwr.gnss_on_ms_total / (double)SIM.ms : 0;
    return r;
}

int main(void) {
    profile_t h = PROFILE_TIER_H, s = PROFILE_TIER_S;
    result_t o = fly(&h, 96, false, false);   /* power saving off: the comparison */
    printf("Tier H, power saving off: night %.1f mW (MCU %.1f, GNSS %.1f, RX %.1f, TX %.1f), %.0f %% in band, "
           "ended %s at %.1f h\n", o.night_mw, o.night_mcu_mw, o.night_gnss_mw, o.night_rx_mw, o.night_tx_mw,
           100 * o.in_band_frac, app_end_name(app.end), o.t_end_h);
    result_t a = fly(&h, 96, false, true);
    printf("Tier H, power saving on:  night %.1f mW (MCU %.1f, GNSS %.1f, RX %.1f, TX %.1f), STOP2 %.0f %% of idle, "
           "GNSS on %.0f %% of the flight, %u windows\n", a.night_mw, a.night_mcu_mw, a.night_gnss_mw, a.night_rx_mw,
           a.night_tx_mw, 100 * a.deep_frac, 100 * a.gnss_on_frac, app.pwr.windows);
    printf("Tier H: float after %.1f h, max %.0f m, %.0f %% of float time in 16-21 km, lowest %.0f m after float, "
           "%.1f h below FL510, ended %s at %.1f h; LoRa beacons %d, log records %d; sand %.0f g true vs %.0f g est; "
           "valve open %.0f s; doser %u pockets\n",
           a.t_float_h, a.z_max, 100 * a.in_band_frac, a.min_after_float, a.hours_below_floor, app_end_name(app.end),
           a.t_end_h, SIM.radio_tx, SIM.log_records, a.sand_true_end, a.sand_est_end, SIM.valve_open_s,
           app.doser.total_pockets);
    CHECK(a.t_float_h > 0 && a.t_float_h < 3, "reached float");
    CHECK(a.z_max < 21500, "never climbed past the ceiling: %.0f", a.z_max);
    CHECK(a.in_band_frac > 0.9, "held 16-21 km: %.0f %%", 100 * a.in_band_frac);
    CHECK(a.hours_below_floor < 0.5, "below FL510 at float: %.1f h", a.hours_below_floor);
    CHECK(app.end == END_GEOFENCE_SEA, "ended by the offshore geofence: %s", app_end_name(app.end));
    CHECK(SIM.released && SIM.landed && SIM.lon > 86.0 && SIM.lon < 90.0, "cut down over the bay: lon %.2f", SIM.lon);
    CHECK(SIM.radio_tx > 100 && SIM.log_records > 100, "beacons and log");
    CHECK(fabs(a.sand_true_end - a.sand_est_end) < 20, "sand estimate within 20 g");
    CHECK(a.night_mw < 0.4 * o.night_mw, "night power cut by more than 60 %%: %.1f vs %.1f mW", a.night_mw, o.night_mw);
    CHECK(a.night_mw < 16.0, "night power inside the 16 mW Tier A budget line: %.1f mW", a.night_mw);
    CHECK(fabs(a.in_band_frac - o.in_band_frac) < 0.05, "steering unchanged: %.0f %% vs %.0f %%",
          100 * a.in_band_frac, 100 * o.in_band_frac);

    result_t b = fly(&s, 30, true, true);
    printf("Tier S: float after %.1f h, %.0f %% in band, %d Iridium reports (%d SBDIX), band now %.0f-%.0f m, "
           "ended %s at %.1f h\n", b.t_float_h, 100 * b.in_band_frac, SIM.mo_count, SIM.sbdix_count,
           app.ctl.band_lo, app.ctl.band_hi, app_end_name(app.end), b.t_end_h);
    CHECK(SIM.mo_count > 40, "Iridium reports: %d", SIM.mo_count);
    CHECK(app.ctl.band_lo == 17000 && app.ctl.band_hi == 18500, "ground command applied");
    CHECK(app.ctl.effort == 1.0f, "effort set");
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
