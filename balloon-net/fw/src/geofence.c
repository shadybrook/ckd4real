#include "geofence.h"

#include "config.h"
#include "fence_india.h"

bool fence_inside_india(float lat, float lon) {
    bool in = false;
    for (int i = 0, j = FENCE_N - 1; i < FENCE_N; j = i++) {
        float xi = FENCE_LONLAT[i][0], yi = FENCE_LONLAT[i][1];
        float xj = FENCE_LONLAT[j][0], yj = FENCE_LONLAT[j][1];
        if ((yi > lat) != (yj > lat) && lon < (xj - xi) * (lat - yi) / (yj - yi + 1e-12f) + xi) in = !in;
    }
    return in;
}

/* distance to each segment in a local equirectangular frame, as sim/geo.py _seg_dist_m */
void fence_distances(float lat, float lon, float *border_m, float *coast_m) {
    const float ky = 111195.0f, kx = 111195.0f * cosf(lat * FW_PI / 180.0f);
    float db = 1e12f, dc = 1e12f;
    for (int i = 0; i < FENCE_N; i++) {
        int k = (i + 1) % FENCE_N;
        float ax = (FENCE_LONLAT[i][0] - lon) * kx, ay = (FENCE_LONLAT[i][1] - lat) * ky;
        float bx = (FENCE_LONLAT[k][0] - lon) * kx, by = (FENCE_LONLAT[k][1] - lat) * ky;
        float abx = bx - ax, aby = by - ay;
        float l2 = abx * abx + aby * aby;
        float t = CLAMP(-(ax * abx + ay * aby) / (l2 > 1e-9f ? l2 : 1e-9f), 0.0f, 1.0f);
        float cx = ax + abx * t, cy = ay + aby * t;
        float d2 = cx * cx + cy * cy;
        bool border = i < FENCE_COAST_START || i == FENCE_N - 1;
        if (border) { if (d2 < db) db = d2; }
        else if (d2 < dc) dc = d2;
    }
    *border_m = sqrtf(db);
    *coast_m = sqrtf(dc);
}

fence_t fence_check(float lat, float lon) {
    float db, dc;
    fence_distances(lat, lon, &db, &dc);
    if (db < FENCE_BORDER_M) return FENCE_BORDER;
    if (!fence_inside_india(lat, lon)) {
        if (dc > FENCE_OFFSHORE_M) return FENCE_SEA;
        if (db < dc) return FENCE_BORDER;
    }
    return FENCE_OK;
}
