#include "atmos.h"

static const float LV[][3] = {   /* hPa, m, C: six months of GFS levels over India */
    {1009, 0, 27.0f}, {850, 1500, 18.7f}, {700, 3100, 9.2f}, {500, 5800, -6.7f}, {300, 9600, -31.3f},
    {250, 10900, -40.5f}, {200, 12400, -51.0f}, {150, 14200, -63.5f}, {100, 16600, -75.5f},
    {70, 18700, -73.7f}, {50, 20700, -66.2f}};

void atmos_state(float z, float *pp, float *tt) {
    const int n = (int)FW_ARRAY_LEN(LV);
    float p, T;
    if (z >= LV[n - 1][1]) {   /* above 50 hPa: isothermal is close enough for a ratio over a few km */
        T = LV[n - 1][2] + 273.15f;
        p = LV[n - 1][0] * 100.0f * expf(-9.80665f * (z - LV[n - 1][1]) / (287.05f * T));
    } else {
        int k = 0;
        while (k < n - 2 && z > LV[k + 1][1]) k++;
        float w = z <= 0 ? 0 : (z - LV[k][1]) / (LV[k + 1][1] - LV[k][1]);
        T = LV[k][2] + w * (LV[k + 1][2] - LV[k][2]) + 273.15f;
        p = expf(logf(LV[k][0]) + w * (logf(LV[k + 1][0]) - logf(LV[k][0]))) * 100.0f;
    }
    *pp = p;
    *tt = T;
}

float atmos_density(float z) {
    float p, T;
    atmos_state(z, &p, &T);
    return p / (287.05f * T);
}
