/* Power policy: when the GNSS is powered, how the LoRa receiver listens, and whether the MCU may enter
 * STOP2. Night budget (docs/ELECTRONICS.md): radio ~15 % listen duty, one GNSS fix per 2 min, MCU ~2 mW.
 * The policy only relaxes in FLOAT, when nothing is moving and no geofence hit is being confirmed. */
#ifndef FW_POWER_H
#define FW_POWER_H

#include "port.h"

#define GNSS_PERIOD_DAY_S 60u       /* by day only on low battery (otherwise continuous: solar-powered) */
#define GNSS_PERIOD_NIGHT_S 120u    /* one per 2 min at night */
#define GNSS_PERIOD_LANDED_S 1800u  /* recovery beacon */
#define GNSS_HOLD_FIXES 3u          /* fixes to collect in a window (the first after a hot start is the roughest) */
#define GNSS_WINDOW_MAX_S 45u       /* give up on a window after this; V_BCKP is kept, so hot starts take ~1-5 s */
#define GNSS_WINDOW_COLD_S 300u     /* after 3 failed windows, allow a cold start */
#define IDLE_AWAKE_MS 100u          /* tick while something needs watching */
#define IDLE_DEEP_MS 1000u          /* tick in STOP2 */

typedef struct {
    bool enabled;                /* false: GNSS always on, radio always listening, no STOP2 (the old behaviour) */
    bool gnss_on, night, deep_ok;
    uint32_t window_start, next_window;   /* board_millis() */
    uint32_t window_fix_ms;      /* fix_ms seen at the window's start */
    uint8_t window_fixes, misses;
    uint32_t sleep_ms;
    uint32_t windows, gnss_on_ms_total;   /* statistics */
} power_t;

struct app;
void power_init(power_t *p);
/* Called once per tick after the app's work; sets gnss power, radio mode and the idle request. */
void power_step(struct app *a, uint32_t now);
/* How old a fix may be and still count as current (covers the gap between windows). */
uint32_t power_fix_max_age_ms(const power_t *p);

#endif
