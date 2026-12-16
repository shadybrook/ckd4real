/* Host simulator behind board.h: a zero-pressure balloon (the sim/balloon.py physics in miniature),
 * a rotating doser, the valve rotor, a GNSS that prints NMEA, a RockBLOCK that answers AT commands,
 * and a radio with an injection queue. Tests drive it with sim_advance(). */
#ifndef FW_SIM_H
#define FW_SIM_H

#include <stdbool.h>
#include <stdint.h>

typedef struct {
    /* balloon */
    double z, w, lat, lon, n_mol, dT;
    double v_max, m_env, m_pay, ballast_g;
    double u0, du_dz, v0;          /* wind: u = u0 + du_dz * z (m/s east), v = v0 */
    double dT_day, dT_night;
    double leak_per_h;
    bool released, landed;
    /* doser */
    double rotor_s, pocket_true_g, bias;
    bool bridged, jammed;
    double sand_dropped_g;
    uint32_t pulses;
    /* valve */
    double valve_deg, valve_open_s;
    bool valve_stuck;
    /* cut-downs */
    double cut_on_s[3];
    /* electrical */
    uint16_t vbat_mv, vsol_mv;
    /* iridium */
    bool sat_on;
    uint32_t sat_on_ms;
    int mo_count, sbdix_count;
    uint8_t last_mo[64];
    int last_mo_len;
    uint8_t mt[64];
    int mt_len;               /* queued MT (one), 0 if none */
    bool sat_fail;            /* SBDIX reports MO failure (no satellite) */
    /* radio */
    int radio_tx;
    uint8_t last_tx[64];
    int last_tx_len;
    uint8_t rx[64];
    int rx_len;               /* one packet waiting */
    /* log */
    int log_records;
    /* clock */
    uint32_t ms;
    uint32_t unix0;           /* GNSS time at ms = 0 */
    bool gnss_on, gnss_fail;
    uint32_t gnss_on_ms, gnss_off_ms;   /* when it was last switched */
    bool gnss_hot;                      /* fixes flow (hot start done) */
    /* energy model at 3.3 V, in mJ; currents in sim_reset_tier_h (ASSUMED, datasheet-typical) */
    bool radio_night;                   /* duty-cycled RX + long preamble */
    double ma_mcu_run, ma_mcu_sleep, ma_mcu_stop2, ma_gnss, ma_rx, ma_tx;
    double e_mcu, e_gnss, e_rx, e_tx;         /* whole flight */
    double en_mcu, en_gnss, en_rx, en_tx;     /* night only (local solar 18:00-06:30) */
    double night_s;
    uint32_t deep_ms, idle_ms;
} sim_t;

extern sim_t SIM;

/* Tier H at Mumbai, 06:00 IST on 2026-01-15, on the ground, ballast weighed. */
void sim_reset_tier_h(void);
void sim_advance(uint32_t ms);
double sim_local_hour(void);
const uint8_t *sim_key(void);

#endif
