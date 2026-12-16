#include "power.h"

#include "board.h"
#include "flight.h"

void power_init(power_t *p) {
    memset(p, 0, sizeof *p);
    p->enabled = true;
    p->gnss_on = true;
}

uint32_t power_fix_max_age_ms(const power_t *p) {
    if (!p->enabled) return 30000u;
    return (GNSS_PERIOD_NIGHT_S * 3u + GNSS_WINDOW_COLD_S) * 1000u;   /* low-battery night period + a cold start */
}

static float hour_of(const app_t *a) {   /* solar time */
    float h = (float)(a->now_unix % 86400u) / 3600.0f + a->gnss.fix.lon / 15.0f;
    while (h >= 24) h -= 24;
    while (h < 0) h += 24;
    return h;
}

/* Everything that needs the GNSS continuously, or the MCU awake at 100 ms. */
static bool needs_gnss(const app_t *a, bool night, bool low_batt) {
    if (a->st == ST_PREFLIGHT || a->st == ST_ASCENT || a->st == ST_TERMINATE || a->st == ST_DESCENT ||
        a->st == ST_NOGO)
        return true;   /* launch detection, the climb through airways, termination and the fall: full rate */
    if (a->fence_hits > 0 || a->dose.active) return true;   /* confirming a geofence hit; measuring a dose */
    /* by day the panels pay for a continuous fix, and the controller and the sand estimator's dose-response
     * observations (made at the full-film ceiling, i.e. by day) are sharper with it */
    return a->st == ST_FLOAT && !night && !low_batt;
}

static bool busy(const app_t *a) {
    return a->doser.st == ACT_BUSY || a->valve.st == ACT_BUSY || a->st == ST_TERMINATE ||
           iridium_busy(&a->ird) || a->mesh.q_len;
}

void power_step(app_t *a, uint32_t now) {
    power_t *p = &a->pwr;
    bool night_now = a->now_unix && !(hour_of(a) > 6.5f && hour_of(a) < 18.0f);
    p->night = p->enabled && a->st == ST_FLOAT && night_now;
    mesh_set_night(&a->mesh, p->night);

    bool low_batt = a->vbat_mv && a->vbat_mv < a->p.vbat_low_mv;
    bool want = true;
    if (p->enabled && !needs_gnss(a, night_now, low_batt)) {
        uint32_t per = a->st == ST_LANDED ? GNSS_PERIOD_LANDED_S : night_now ? GNSS_PERIOD_NIGHT_S : GNSS_PERIOD_DAY_S;
        if (low_batt) per *= 3u;
        if (p->gnss_on) {
            /* in a window: stay on until enough fresh fixes, or give up */
            if (a->gnss.fix.valid && a->gnss.fix.fix_ms != p->window_fix_ms) {
                p->window_fix_ms = a->gnss.fix.fix_ms;
                p->window_fixes++;
            }
            uint32_t max_s = p->misses >= 3 ? GNSS_WINDOW_COLD_S : GNSS_WINDOW_MAX_S;
            if (p->window_fixes >= GNSS_HOLD_FIXES) { want = false; p->misses = 0; }
            else if (now - p->window_start >= max_s * 1000u) { want = false; if (p->misses < 255) p->misses++; }
            if (!want) p->next_window = p->window_start + per * 1000u;
        } else {
            want = (int32_t)(now - p->next_window) >= 0;
        }
    }
    if (want && !p->gnss_on) {
        p->window_start = now;
        p->window_fix_ms = a->gnss.fix.fix_ms;
        p->window_fixes = 0;
        p->windows++;
    }
    if (p->gnss_on) p->gnss_on_ms_total += now - a->t_tick_prev;
    if (want != p->gnss_on) board_gnss_power(want);
    p->gnss_on = want;

    p->deep_ok = p->enabled && !p->gnss_on && !busy(a) && !(a->p.has_iridium && a->ird.step != IRD_OFF);
    p->sleep_ms = p->deep_ok ? IDLE_DEEP_MS : IDLE_AWAKE_MS;
    if (a->mesh.q_len) {   /* wake for a pending relay */
        int32_t dt = (int32_t)(a->mesh.q_at - now);
        if (dt < (int32_t)p->sleep_ms) p->sleep_ms = dt > 1 ? (uint32_t)dt : 1u;
    }
}
