/* Altitude controller: the sim's ValBal-style bang-bang (sim/balloon.py fly_gen), run once a minute.
 * Steering is done on the ground (forecast winds) and arrives as a band; with no contact the balloon
 * keeps its last band. Plus WindBorne's safe-altitude floor and aircraft-avoidance windows. */
#ifndef FW_CONTROL_H
#define FW_CONTROL_H

#include "port.h"

typedef struct {
    float band_lo, band_hi;      /* m */
    float effort;                /* 1 = sim default; higher reacts to smaller speed errors */
    float safe_alt;              /* m */
    float avoid_lo, avoid_hi;    /* forbidden band, active while now < avoid_until */
    uint32_t avoid_until;        /* unix s */
    bool reached_float;
    enum { LAST_NONE, LAST_VENT, LAST_DROP } last;
    uint32_t t_last;             /* unix s of the last action */
} control_t;

typedef struct {
    uint32_t vent_ms;            /* open the valve this long (0 = no) */
    int pockets;                 /* dose this many (0 = no) */
    bool below_floor;            /* sinking below safe_alt with no sand left to stop it */
} control_out_t;

void control_init(control_t *c, float lo, float hi, float safe_alt);
float control_target(const control_t *c, uint32_t now);
/* z, vz: GNSS; sand_q05: cautious sand estimate; reserve: profile reserve_g. */
control_out_t control_step(control_t *c, uint32_t now, float z, float vz, bool has_valve,
                           float sand_q05, float reserve, float pocket_g, float drop_g_per_s);

#endif
