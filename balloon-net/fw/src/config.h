/* Flight profiles. One firmware image; the profile is chosen at build time (-DFW_PROFILE=...) or by
 * the key page. Numbers match sim/balloon.py and sim/mass_cost.py. */
#ifndef FW_CONFIG_H
#define FW_CONFIG_H

#include "port.h"

typedef struct {
    const char *name;
    bool has_valve;          /* vent valve on M2 + hall on SDA */
    bool has_iridium;        /* S1 board + RockBLOCK 9603 */
    bool airborne_gnss;      /* u-blox MAX-M10S (works above 18 km) rather than ATGM336H */
    float band_lo_m, band_hi_m;   /* default altitude band until the ground sends one */
    float safe_alt_m;        /* floor: dose regardless of lock-out below this once at float */
    float reserve_g;         /* stop dosing for steering when the cautious sand estimate reaches this */
    float sand0_g;           /* weighed into the hopper */
    float mass0_g;           /* whole flight train at launch, weighed, without gas */
    float pocket_g;          /* bench calibration: 200 pockets of the flight sand, weighed */
    float drop_g_per_s;      /* sand flow the controller assumes (sim: 0.2 g/s) */
    float max_days;          /* dead-man: terminate after this */
    uint16_t lora_period_s;  /* LoRa telemetry beacon */
    uint16_t sat_period_day_s, sat_period_night_s;
    uint16_t vbat_low_mv, vbat_crit_mv;
} profile_t;

/* Tier L: 2.65 m open-appendix tetroon, no valve, floats ~12 km; sand only. */
#define PROFILE_TIER_L { "tierL", false, false, false, 11000.0f, 12500.0f, 6000.0f, 20.0f, 250.0f, 643.0f, \
                         0.62f, 0.2f, 6.0f, 600, 0, 0, 2400, 2000 }
/* Tier L+: 4.8 m tetroon + valve, steers 14.5-19 km. */
#define PROFILE_TIER_LP { "tierL+", true, false, true, 16000.0f, 17500.0f, 13000.0f, 20.0f, 300.0f, 1270.0f, \
                          0.62f, 0.2f, 8.0f, 600, 0, 0, 2400, 2000 }
/* Tier H: 4.93 m 15 um mLLDPE tetroon + valve, steers 16-20.5 km, above all airline traffic (FL510). */
#define PROFILE_TIER_H { "tierH", true, false, true, 18500.0f, 20000.0f, 15600.0f, 20.0f, 300.0f, 1148.0f, \
                         0.62f, 0.2f, 10.0f, 600, 0, 0, 2400, 2000 }
/* Tier S: Iridium shepherd (S1 + RockBLOCK), LiPo thresholds. */
#define PROFILE_TIER_S { "tierS", true, true, true, 18500.0f, 20000.0f, 15600.0f, 20.0f, 300.0f, 1244.0f, \
                         0.62f, 0.2f, 14.0f, 600, 900, 1800, 3400, 3200 }

#ifndef FW_PROFILE
#define FW_PROFILE PROFILE_TIER_H
#endif

/* Geofence (sim/geo.py geofence_violation): cut down within 150 km of a land border, or > 250 km out to sea. */
#define FENCE_BORDER_M 150e3f
#define FENCE_OFFSHORE_M 250e3f
#define FENCE_CONFIRM 3            /* consecutive violating fixes, 1 min apart, before terminating */
#define GNSS_LOST_TERMINATE_S (12u * 3600u)

#define CUT_BURN_MS 8000u
#define CUT_SECOND_AFTER_MS 120000u   /* fire the payload-line cutter too if still not falling */

#endif
