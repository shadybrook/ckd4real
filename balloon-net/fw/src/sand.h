/* How much sand is left, without a load cell: the particle filter of sim/sand_estimate.py, 200 particles.
 *
 * Inputs the board really has:
 *   counts   one hall pulse per 0.62 g pocket (cad/doser.py, 4 magnets)
 *   dose     altitude response to a dose, when the film was full beforehand (at the ceiling)
 *   ceiling  the day's full-film float height; total mass follows from rho(z) * V * lift = M.
 *            Valid only for an open appendix, or a valved balloon that has not vented since the last one.
 * Particle state: grams-per-pocket bias b, air-ingress rate, sand left r, hopper-bridged flag. */
#ifndef FW_SAND_H
#define FW_SAND_H

#include "port.h"

#define SAND_N 200

typedef struct {
    float b[SAND_N], rate[SAND_N], r[SAND_N], r1[SAND_N], w[SAND_N];
    uint8_t blocked[SAND_N];
    float sand0, mass0, cal;
    float rho1, t1_days;     /* first ceiling: reference */
    bool have_ceiling;
    uint32_t rng;
    float counted_left;      /* dead reckoning from counts alone, for telemetry and comparison */
} sand_t;

typedef struct { float mean, q05, q95, p_blocked, bias; } sand_summary_t;

void sand_init(sand_t *s, float sand0_g, float mass0_g, float pocket_cal_g, uint32_t seed);
/* After a dose: pockets the hall counted, and the observed grams (NAN-free: pass obs_valid=false if none). */
void sand_dose(sand_t *s, int pockets, bool obs_valid, float obs_g);
/* Daily ceiling: density of the air at the full-film float height, and time since launch. */
void sand_ceiling(sand_t *s, float t_days, float rho);
sand_summary_t sand_summary(const sand_t *s);
/* Grams dropped, from the full-film float rising z0 -> z1 after a dose: M (1 - rho(z1)/rho(z0)). */
float sand_dose_response_g(float mass_g, float z0, float z1);

#endif
