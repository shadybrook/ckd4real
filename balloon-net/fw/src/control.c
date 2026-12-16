#include "control.h"

#define LOCKOUT_S 1200u      /* 20 min between opposite actions (sim) */
#define DEADBAND 0.8f        /* m/s around the velocity set-point (sim) */

void control_init(control_t *c, float lo, float hi, float safe_alt) {
    memset(c, 0, sizeof *c);
    c->band_lo = lo;
    c->band_hi = hi;
    c->effort = 1.0f;
    c->safe_alt = safe_alt;
}

/* Target = middle of the band, pushed out of an active avoidance band to its nearer edge (+200 m). */
float control_target(const control_t *c, uint32_t now) {
    float t = 0.5f * (c->band_lo + c->band_hi);
    if (now < c->avoid_until && t > c->avoid_lo - 200.0f && t < c->avoid_hi + 200.0f)
        t = (t - c->avoid_lo < c->avoid_hi - t) ? c->avoid_lo - 200.0f : c->avoid_hi + 200.0f;
    return t > c->safe_alt + 300.0f ? t : c->safe_alt + 300.0f;
}

control_out_t control_step(control_t *c, uint32_t now, float z, float vz, bool has_valve,
                           float sand_q05, float reserve, float pocket_g, float drop_g_per_s) {
    control_out_t o = {0, 0, false};
    float tgt = control_target(c, now);
    if (!c->reached_float) {
        if (z > tgt - 4000.0f) c->reached_float = true;
        else return o;   /* ascent: hands off */
    }
    float err = z - tgt;
    float band = 0.5f * (c->band_hi - c->band_lo);
    float w_des = CLAMP(-err / 1000.0f, -1.0f, 1.0f);
    float db = DEADBAND / (c->effort > 0.1f ? c->effort : 0.1f);
    float pulse_s = (fabsf(err) < 2.0f * band && fabsf(vz) < 2.0f) ? 15.0f : 60.0f;
    bool may_vent = c->last != LAST_DROP || now - c->t_last > LOCKOUT_S;
    bool may_drop = c->last != LAST_VENT || now - c->t_last > LOCKOUT_S;
    bool floor = z < c->safe_alt && vz < 0.0f;   /* WindBorne's "safe alt": never sink below it */
    if (has_valve && vz > w_des + db && may_vent && z > c->safe_alt + 300.0f) {
        o.vent_ms = (uint32_t)(pulse_s * 1000.0f);
        c->last = LAST_VENT;
        c->t_last = now;
    } else if ((vz < w_des - db && may_drop) || floor) {
        bool sand_ok = sand_q05 > reserve || (floor && sand_q05 > 0.0f);
        if (sand_ok) {
            int n = (int)(pulse_s * drop_g_per_s / pocket_g + 0.5f);
            o.pockets = n > 0 ? n : 1;
            c->last = LAST_DROP;
            c->t_last = now;
        } else if (floor) {
            o.below_floor = true;
        }
    }
    return o;
}
