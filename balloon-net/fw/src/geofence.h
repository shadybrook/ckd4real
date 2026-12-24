/* Geofence, the same rule the simulator flies (sim/geo.py geofence_violation). */
#ifndef FW_GEOFENCE_H
#define FW_GEOFENCE_H

#include "port.h"

typedef enum { FENCE_OK = 0, FENCE_BORDER = 1, FENCE_SEA = 2 } fence_t;

bool fence_inside_india(float lat, float lon);
void fence_distances(float lat, float lon, float *border_m, float *coast_m);
fence_t fence_check(float lat, float lon);

#endif
