/* Mean atmosphere over India (sim/envelope_design.py GFS_MEAN): density for the sand estimator's
 * daily-ceiling observation when the ground has not sent an analysis value. */
#ifndef FW_ATMOS_H
#define FW_ATMOS_H

#include "port.h"

float atmos_density(float z_m);   /* kg/m^3 */
void atmos_state(float z_m, float *p_pa, float *t_k);

#endif
