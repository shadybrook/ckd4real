#include "sand.h"

#include "atmos.h"

#define POCKET_JITTER 0.04f   /* pocket-to-pocket scatter, ASSUMED */
#define LOW_LEVEL 15.0f       /* g left below which pockets come up part-full */
#define SIGMA_DOSE 1.0f       /* g, ASSUMED */
#define SIGMA_CEIL 0.0106f    /* 0.75 % x sqrt 2, ASSUMED */
#define AIR_MEAN 0.010f       /* per day */
#define AIR_SD 0.007f
#define M_AIR 28.96f
#define M_H2 2.016f

static float urand(sand_t *s) {   /* xorshift32 -> (0, 1) */
    uint32_t x = s->rng;
    x ^= x << 13; x ^= x >> 17; x ^= x << 5;
    s->rng = x;
    return ((float)(x >> 8) + 0.5f) / 16777216.0f;
}

static float nrand(sand_t *s) {   /* Box-Muller */
    float u1 = urand(s), u2 = urand(s);
    return sqrtf(-2.0f * logf(u1)) * cosf(2.0f * FW_PI * u2);
}

static float fillf(float r) { return CLAMP(r / LOW_LEVEL, 0.0f, 1.0f); }

static float lift_factor(float air) { return 1.0f - ((1 - air) * M_H2 + air * M_AIR) / M_AIR; }

void sand_init(sand_t *s, float sand0, float mass0, float cal, uint32_t seed) {
    memset(s, 0, sizeof *s);
    s->rng = seed ? seed : 0x9E3779B9u;
    s->sand0 = sand0; s->mass0 = mass0; s->cal = cal;
    s->counted_left = sand0;
    for (int i = 0; i < SAND_N; i++) {
        s->b[i] = 1.0f + 0.08f * nrand(s);
        float rt = AIR_MEAN + AIR_SD * nrand(s);
        s->rate[i] = rt > 0 ? rt : 0;
        s->r[i] = sand0;
        s->w[i] = 1.0f / SAND_N;
    }
}

static void weigh(sand_t *s, const float *like) {
    float sum = 0, sum2 = 0;
    for (int i = 0; i < SAND_N; i++) { s->w[i] *= like[i] + 1e-30f; sum += s->w[i]; }
    if (sum <= 0) { for (int i = 0; i < SAND_N; i++) s->w[i] = 1.0f / SAND_N; return; }
    for (int i = 0; i < SAND_N; i++) { s->w[i] /= sum; sum2 += s->w[i] * s->w[i]; }
    if (1.0f / sum2 >= SAND_N / 2) return;
    /* systematic resampling, small jitter on the static parameters */
    static float nb[SAND_N], nrt[SAND_N], nr[SAND_N], nr1[SAND_N];
    static uint8_t nbl[SAND_N];
    float u = urand(s) / SAND_N, c = s->w[0];
    int j = 0;
    for (int i = 0; i < SAND_N; i++) {
        float pos = u + (float)i / SAND_N;
        while (pos > c && j < SAND_N - 1) c += s->w[++j];
        nb[i] = s->b[j] + 0.004f * nrand(s);
        float rt = s->rate[j] + 0.0003f * nrand(s);
        nrt[i] = rt > 0 ? rt : 0;
        nr[i] = s->r[j]; nr1[i] = s->r1[j]; nbl[i] = s->blocked[j];
    }
    memcpy(s->b, nb, sizeof nb); memcpy(s->rate, nrt, sizeof nrt);
    memcpy(s->r, nr, sizeof nr); memcpy(s->r1, nr1, sizeof nr1); memcpy(s->blocked, nbl, sizeof nbl);
    for (int i = 0; i < SAND_N; i++) s->w[i] = 1.0f / SAND_N;
}

void sand_dose(sand_t *s, int pockets, bool obs_valid, float obs_g) {
    static float like[SAND_N];
    for (int k = 0; k < pockets; k++) {
        float d = s->cal * fillf(s->counted_left);
        s->counted_left = s->counted_left > d ? s->counted_left - d : 0;
    }
    for (int i = 0; i < SAND_N; i++) {
        if (!s->blocked[i] && urand(s) < 0.02f) s->blocked[i] = 1;
        else if (s->blocked[i] && urand(s) < 0.2f) s->blocked[i] = 0;
        float dm = 0;
        if (!s->blocked[i])
            for (int k = 0; k < pockets; k++) {
                float j = 1.0f + POCKET_JITTER * nrand(s);
                float d = s->cal * s->b[i] * fillf(s->r[i] - dm) * (j > 0 ? j : 0);
                dm += d;
            }
        if (dm > s->r[i]) dm = s->r[i];
        s->r[i] -= dm;
        float e = (obs_g - dm) / SIGMA_DOSE;
        like[i] = obs_valid ? expf(-0.5f * e * e) : 1.0f;
    }
    if (obs_valid) weigh(s, like);
}

void sand_ceiling(sand_t *s, float t_days, float rho) {
    if (!s->have_ceiling) {   /* first full-film afternoon calibrates volume x lift */
        s->have_ceiling = true;
        s->rho1 = rho;
        s->t1_days = t_days;
        memcpy(s->r1, s->r, sizeof s->r);
        return;
    }
    static float like[SAND_N];
    float y = logf(rho / s->rho1);
    for (int i = 0; i < SAND_N; i++) {
        float m = s->mass0 - (s->sand0 - s->r[i]), m1 = s->mass0 - (s->sand0 - s->r1[i]);
        float pred = logf(m / m1) - logf(lift_factor(s->rate[i] * t_days) / lift_factor(s->rate[i] * s->t1_days));
        float e = (y - pred) / SIGMA_CEIL;
        like[i] = expf(-0.5f * e * e);
    }
    weigh(s, like);
}

sand_summary_t sand_summary(const sand_t *s) {
    sand_summary_t o = {0, 0, 0, 0, 0};
    for (int i = 0; i < SAND_N; i++) {
        o.mean += s->w[i] * s->r[i];
        o.p_blocked += s->blocked[i] ? s->w[i] : 0;
        o.bias += s->w[i] * s->b[i];
    }
    /* weighted quantiles by selection: N is small, O(N^2) is fine once per dose */
    float lo = 0, hi = s->sand0;
    for (int pass = 0; pass < 2; pass++) {
        float target = pass ? 0.95f : 0.05f, best = s->sand0;
        for (int i = 0; i < SAND_N; i++) {
            float below = 0;
            for (int j = 0; j < SAND_N; j++) if (s->r[j] <= s->r[i]) below += s->w[j];
            if (below >= target && s->r[i] < best) best = s->r[i];
        }
        if (pass) hi = best; else lo = best;
    }
    o.q05 = lo; o.q95 = hi;
    return o;
}

float sand_dose_response_g(float mass_g, float z0, float z1) {
    return mass_g * (1.0f - atmos_density(z1) / atmos_density(z0));
}
