/* The flight application: states, schedules, safety. main() calls app_init(), app_preflight(), then
 * app_tick() every ~100 ms forever (sleeping between ticks on the target). */
#ifndef FW_FLIGHT_H
#define FW_FLIGHT_H

#include "actuators.h"
#include "config.h"
#include "control.h"
#include "gnss.h"
#include "iridium.h"
#include "mesh.h"
#include "power.h"
#include "sand.h"
#include "telemetry.h"

typedef enum { ST_PREFLIGHT, ST_ASCENT, ST_FLOAT, ST_TERMINATE, ST_DESCENT, ST_LANDED, ST_NOGO } state_t;
typedef enum {
    END_NONE, END_GEOFENCE_BORDER, END_GEOFENCE_SEA, END_COMMAND, END_MAX_DAYS, END_GNSS_LOST, END_SAND_OUT
} end_t;

typedef struct app {
    profile_t p;
    state_t st;
    end_t end;
    gnss_t gnss;
    sand_t sand;
    control_t ctl;
    doser_t doser;
    valve_t valve;
    iridium_t ird;
    mesh_t mesh;
    uint8_t key[32];
    uint16_t id, cmd_seq, telem_seq;
    uint8_t flags;
    float ground_alt;
    bool have_ground;
    uint32_t launch_unix, now_unix, last_fix_unix;
    uint32_t t_ctl, t_lora, t_sat, t_log, t_fence;   /* board_millis() of the last run */
    uint8_t fence_hits;
    power_t pwr;
    uint16_t vbat_mv;                 /* sampled every 10 s */
    uint32_t t_vbat, t_tick_prev;
    uint32_t ctl_fix_ms, fence_fix_ms;   /* fix_ms last used by the controller / the geofence */
    /* termination */
    uint32_t t_cut, t_landed_check;
    uint8_t cut_stage;
    /* sand estimator bookkeeping */
    struct { bool active, valid; int pockets; float z0; uint32_t t_done; } dose;
    struct { float day_max_z; int day; bool done_today; float rho_override; } ceil;
    uint32_t pockets_cmd;
} app_t;

void app_init(app_t *a, const profile_t *p);
bool app_preflight(app_t *a);   /* self-tests; false = do not launch (ST_NOGO) */
/* One pass of the app. Returns how long the board may idle before the next tick; a->pwr.deep_ok says
 * whether that idle may be STOP2. The loop is: for (;;) board_idle(app_tick(&a), a.pwr.deep_ok); */
uint32_t app_tick(app_t *a);
void app_apply_command(app_t *a, const uint8_t *buf, size_t n);
void app_terminate(app_t *a, end_t why);
const char *app_end_name(end_t e);

#endif
