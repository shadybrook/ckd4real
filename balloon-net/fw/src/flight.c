#include "flight.h"

#include "atmos.h"
#include "board.h"
#include "geofence.h"

#define CTL_PERIOD_MS 60000u
#define LOG_PERIOD_MS 600000u
#define DOSE_RESPONSE_WAIT_S 600u

const char *app_end_name(end_t e) {
    static const char *n[] = {"none", "geofence_border", "geofence_sea", "command", "max_days", "gnss_lost", "sand_out"};
    return (unsigned)e < FW_ARRAY_LEN(n) ? n[e] : "?";
}

void app_init(app_t *a, const profile_t *p) {
    memset(a, 0, sizeof *a);
    a->p = *p;
    a->st = ST_PREFLIGHT;
    a->id = board_id();
    board_hmac_key(a->key);
    gnss_init(&a->gnss);
    sand_init(&a->sand, p->sand0_g, p->mass0_g, p->pocket_g, board_random());
    control_init(&a->ctl, p->band_lo_m, p->band_hi_m, p->safe_alt_m);
    iridium_init(&a->ird);
    mesh_init(&a->mesh, a->id);
    power_init(&a->pwr);
    a->ceil.day = -1;
    board_drv_sleep(true);
    board_cutdown(CUT_NECK, false);
    board_cutdown(CUT_LINE, false);
    board_gnss_power(true);
}

bool app_preflight(app_t *a) {
    /* WindBorne runs an actuator test on the launch rig; so do we. */
    uint8_t cmd[32];
    size_t n = gnss_airborne_cmd(a->p.airborne_gnss, cmd);
    board_gnss_write(cmd, n);
    bool ok = true;
    if (a->p.has_valve && !valve_selftest(&a->valve)) { a->flags |= TF_VALVE_FAULT; ok = false; }
    if (!ok) a->st = ST_NOGO;
    return ok;
}

static float local_hour(const app_t *a) {   /* solar time from longitude */
    float h = (float)(a->now_unix % 86400u) / 3600.0f + a->gnss.fix.lon / 15.0f;
    while (h >= 24) h -= 24;
    while (h < 0) h += 24;
    return h;
}

static float sand_left_mean(const app_t *a) { return sand_summary(&a->sand).mean; }

static void start_dose(app_t *a, int pockets, uint32_t now) {
    if (a->doser.st == ACT_BUSY || pockets <= 0) return;
    const gnss_fix_t *f = &a->gnss.fix;
    /* a dose-response observation needs the film full beforehand: at the day's ceiling and level */
    a->dose.valid = a->st == ST_FLOAT && f->valid && fabsf(f->vz_mps) < 0.3f &&
                    f->alt_m > a->ceil.day_max_z - 150.0f && a->valve.st != ACT_BUSY;
    a->dose.active = true;
    a->dose.z0 = f->alt_m;
    a->dose.pockets = 0;
    a->pockets_cmd += (uint32_t)pockets;
    doser_start(&a->doser, pockets, now);
}

static void dose_bookkeeping(app_t *a) {
    if (!a->dose.active) return;
    if (a->doser.st == ACT_DONE || a->doser.st == ACT_FAULT) {
        a->dose.pockets = a->doser.got;
        if (a->doser.st == ACT_FAULT) a->flags |= TF_DOSER_FAULT;
        a->doser.st = ACT_IDLE;
        if (!a->dose.valid) {
            sand_dose(&a->sand, a->dose.pockets, false, 0);
            a->dose.active = false;
        } else {
            a->dose.t_done = a->now_unix;
        }
        return;
    }
    if (a->doser.st == ACT_IDLE && a->dose.valid && a->now_unix - a->dose.t_done >= DOSE_RESPONSE_WAIT_S) {
        bool still = a->valve.st != ACT_BUSY && !a->valve.vented_since_ceiling;
        float m = a->p.mass0_g - (a->p.sand0_g - sand_left_mean(a));
        float obs = sand_dose_response_g(m, a->dose.z0, a->gnss.fix.alt_m);
        sand_dose(&a->sand, a->dose.pockets, still, obs);
        a->dose.active = false;
    }
}

/* Track the day's full-film ceiling (early afternoon, no venting since the last one) for the estimator. */
static void ceiling_bookkeeping(app_t *a) {
    if (a->st != ST_FLOAT || !a->gnss.fix.valid) return;
    int day = (int)((a->now_unix - a->launch_unix) / 86400u);
    float h = local_hour(a);
    if (day != a->ceil.day) { a->ceil.day = day; a->ceil.day_max_z = 0; a->ceil.done_today = false; }
    if (h >= 11.0f && h < 15.0f && a->gnss.fix.alt_m > a->ceil.day_max_z) a->ceil.day_max_z = a->gnss.fix.alt_m;
    if (h >= 15.0f && !a->ceil.done_today && a->ceil.day_max_z > 0) {
        a->ceil.done_today = true;
        if (!a->valve.vented_since_ceiling) {
            float rho = a->ceil.rho_override > 0 ? a->ceil.rho_override : atmos_density(a->ceil.day_max_z);
            sand_ceiling(&a->sand, (float)(a->now_unix - a->launch_unix) / 86400.0f, rho);
        }
        a->valve.vented_since_ceiling = false;
        a->ceil.rho_override = 0;
    }
}

void app_terminate(app_t *a, end_t why) {
    if (a->st == ST_TERMINATE || a->st == ST_DESCENT || a->st == ST_LANDED) return;
    a->end = why;
    a->st = ST_TERMINATE;
    a->flags |= TF_TERMINATED;
    if (why == END_GEOFENCE_BORDER || why == END_GEOFENCE_SEA) a->flags |= TF_GEOFENCE;
    a->cut_stage = 0;
}

static void termination_step(app_t *a, uint32_t now) {
    switch (a->cut_stage) {
    case 0: board_cutdown(CUT_NECK, true); a->t_cut = now; a->cut_stage = 1; break;
    case 1: if (now - a->t_cut >= CUT_BURN_MS) { board_cutdown(CUT_NECK, false); a->cut_stage = 2; } break;
    case 2:
        if (now - a->t_cut >= CUT_SECOND_AFTER_MS) {
            if (a->gnss.fix.vz_mps > -2.0f) { board_cutdown(CUT_LINE, true); a->t_cut = now; a->cut_stage = 3; }
            else { a->st = ST_DESCENT; }
        }
        break;
    case 3: if (now - a->t_cut >= CUT_BURN_MS) { board_cutdown(CUT_LINE, false); a->st = ST_DESCENT; } break;
    }
}

void app_apply_command(app_t *a, const uint8_t *buf, size_t n) {
    cmd_t c;
    if (!cmd_decode(buf, n, a->key, a->id, &a->cmd_seq, &c)) return;
    const uint8_t *g = c.args;
    uint32_t now = board_millis();
    switch (c.type) {
    case CMD_SET_BAND:
        if (c.nargs >= 2 && g[1] > g[0]) {
            a->ctl.band_lo = g[0] * 100.0f;
            a->ctl.band_hi = g[1] * 100.0f;
            if (c.nargs >= 3 && g[2]) a->ctl.effort = g[2] / 10.0f;
        }
        break;
    case CMD_SAFE_ALT: if (c.nargs >= 1) a->ctl.safe_alt = g[0] * 100.0f; break;
    case CMD_AVOID:
        if (c.nargs >= 4) {
            a->ctl.avoid_lo = g[0] * 100.0f;
            a->ctl.avoid_hi = g[1] * 100.0f;
            a->ctl.avoid_until = a->now_unix + get_u16(g + 2) * 60u;
        }
        break;
    case CMD_VENT: if (c.nargs >= 1 && a->p.has_valve) valve_start(&a->valve, g[0] * 1000u, now); break;
    case CMD_DOSE: if (c.nargs >= 1) start_dose(a, g[0], now); break;
    case CMD_CEIL_RHO: if (c.nargs >= 2) a->ceil.rho_override = get_u16(g) * 1e-5f; break;   /* 1e-5 kg/m^3 */
    case CMD_RELAY: if (c.nargs > 2) mesh_send(&a->mesh, MESH_CMD, g + 2, c.nargs - 2u, now); break;
    case CMD_CUTDOWN: if (c.nargs >= 4 && get_u32(g) == CUTDOWN_MAGIC) app_terminate(a, END_COMMAND); break;
    default: break;
    }
}

static void build_telem(app_t *a, telem_t *t, bool with_neighbours) {
    memset(t, 0, sizeof *t);
    sand_summary_t s = sand_summary(&a->sand);
    t->seq = ++a->telem_seq;
    t->unix = a->now_unix;
    t->lat = a->gnss.fix.lat; t->lon = a->gnss.fix.lon;
    t->alt_m = a->gnss.fix.alt_m; t->vz_mps = a->gnss.fix.vz_mps;
    t->sand_q05 = s.q05; t->sand_med = s.mean;
    t->vbat_mv = board_vbat_mv(); t->vsol_mv = board_vsol_mv();
    t->temp_c = board_temp_c();
    if (s.p_blocked > 0.8f) a->flags |= TF_BRIDGE; else a->flags &= (uint8_t)~TF_BRIDGE;
    if (s.q05 <= a->p.reserve_g) a->flags |= TF_RESERVE;
    if (!a->gnss.fix.valid) a->flags |= TF_NO_FIX; else a->flags &= (uint8_t)~TF_NO_FIX;
    if (t->vbat_mv < a->p.vbat_low_mv) a->flags |= TF_LOW_BATT; else a->flags &= (uint8_t)~TF_LOW_BATT;
    t->flags = a->flags;
    t->band_lo = a->ctl.band_lo; t->band_hi = a->ctl.band_hi;
    t->relayed = a->mesh.relayed;
    t->state = (uint8_t)(a->st | (a->end << 4));
    if (with_neighbours) {
        mesh_nb_t nb[2];
        int k = mesh_take_neighbours(&a->mesh, a->now_unix, nb);
        for (int i = 0; i < k; i++)
            t->nb[i] = (neighbour_t){nb[i].id, nb[i].lat, nb[i].lon, nb[i].alt, true};
    }
}

static void every_minute(app_t *a, uint32_t now) {
    const gnss_fix_t *f = &a->gnss.fix;
    bool flying = a->st == ST_ASCENT || a->st == ST_FLOAT;
    if (f->valid && f->unix) a->last_fix_unix = f->unix;   /* the fix's own time, not the extrapolated clock */
    bool new_fix = f->valid && f->fix_ms != a->ctl_fix_ms;   /* duty-cycled GNSS: act once per fix */
    if (a->st == ST_PREFLIGHT && f->valid) {
        if (!a->have_ground) { a->ground_alt = f->alt_m; a->have_ground = true; }
        if (f->alt_m > a->ground_alt + 150.0f && f->vz_mps > 1.0f) { a->st = ST_ASCENT; a->launch_unix = a->now_unix; }
    }
    if (flying) {
        /* geofence: the same rule as the simulator, confirmed on consecutive fixes */
        if (f->valid && f->fix_ms != a->fence_fix_ms) {
            a->fence_fix_ms = f->fix_ms;
            fence_t fz = fence_check(f->lat, f->lon);
            a->fence_hits = fz ? (uint8_t)(a->fence_hits + 1) : 0;
            if (a->fence_hits >= FENCE_CONFIRM) app_terminate(a, fz == FENCE_SEA ? END_GEOFENCE_SEA : END_GEOFENCE_BORDER);
        }
        if (a->now_unix - a->launch_unix > (uint32_t)(a->p.max_days * 86400.0f)) app_terminate(a, END_MAX_DAYS);
        if (a->now_unix - a->last_fix_unix > GNSS_LOST_TERMINATE_S) app_terminate(a, END_GNSS_LOST);
    }
    if ((a->st == ST_ASCENT || a->st == ST_FLOAT) && new_fix) {
        a->ctl_fix_ms = f->fix_ms;
        sand_summary_t s = sand_summary(&a->sand);
        control_out_t o = control_step(&a->ctl, a->now_unix, f->alt_m, f->vz_mps, a->p.has_valve,
                                       s.q05, a->p.reserve_g, a->p.pocket_g, a->p.drop_g_per_s);
        if (a->ctl.reached_float) a->st = ST_FLOAT;
        if (o.vent_ms && a->valve.st != ACT_BUSY) valve_start(&a->valve, o.vent_ms, now);
        if (o.pockets) start_dose(a, o.pockets, now);
        if (o.below_floor && f->alt_m < a->ctl.safe_alt - 1500.0f) app_terminate(a, END_SAND_OUT);
    }
    ceiling_bookkeeping(a);
    if (a->st == ST_DESCENT && f->valid && f->alt_m < 1500.0f && fabsf(f->vz_mps) < 0.5f) {
        if (!a->t_landed_check) a->t_landed_check = a->now_unix;
        else if (a->now_unix - a->t_landed_check > 300u) a->st = ST_LANDED;
    }
}

uint32_t app_tick(app_t *a) {
    uint32_t now = board_millis();
    board_watchdog_kick();
    int c;
    while ((c = board_gnss_getc()) >= 0) gnss_feed(&a->gnss, (char)c, now);
    /* wall clock: the last fix's time carried forward on the board clock, so schedules keep running while
     * the GNSS is off between windows */
    if (a->gnss.clock_unix) a->now_unix = a->gnss.clock_unix + (now - a->gnss.clock_ms) / 1000u;
    if (a->gnss.fix.valid && now - a->gnss.fix.fix_ms > power_fix_max_age_ms(&a->pwr)) a->gnss.fix.valid = false;
    if (!a->vbat_mv || now - a->t_vbat >= 10000u) { a->t_vbat = now; a->vbat_mv = board_vbat_mv(); }
    mesh_note_time(&a->mesh, a->now_unix);

    doser_poll(&a->doser, now);
    valve_poll(&a->valve, now);
    if (a->valve.st == ACT_FAULT) { a->flags |= TF_VALVE_FAULT; a->valve.st = ACT_IDLE; }
    else if (a->valve.st == ACT_DONE) a->valve.st = ACT_IDLE;
    dose_bookkeeping(a);
    mesh_poll(&a->mesh, now, a->gnss.fix.lat, a->gnss.fix.lon);
    if (a->p.has_iridium) iridium_poll(&a->ird, now);

    if (a->ird.mt_ready) { a->ird.mt_ready = false; app_apply_command(a, a->ird.mt, a->ird.mt_len); }
    if (a->mesh.cmd_ready) { a->mesh.cmd_ready = false; app_apply_command(a, a->mesh.cmd, a->mesh.cmd_len); }

    if (a->st == ST_TERMINATE) termination_step(a, now);
    if (now - a->t_ctl >= CTL_PERIOD_MS) { a->t_ctl = now; every_minute(a, now); }

    uint16_t vb = a->vbat_mv;
    bool crit = vb < a->p.vbat_crit_mv;
    uint32_t lora_ms = (uint32_t)a->p.lora_period_s * 1000u * (crit ? 3u : 1u);
    if (now - a->t_lora >= lora_ms) {
        a->t_lora = now;
        telem_t t;
        uint8_t b[TELEM_LEN];
        build_telem(a, &t, false);
        telem_pack(&t, b);
        mesh_send(&a->mesh, MESH_TELEM, b, TELEM_LEN, now);
    }
    if (a->p.has_iridium && !iridium_busy(&a->ird) && vb >= a->p.vbat_low_mv) {
        float h = local_hour(a);
        bool day = h > 6.5f && h < 18.0f;
        uint32_t per = a->st == ST_LANDED ? 6u * 3600u : (day ? a->p.sat_period_day_s : a->p.sat_period_night_s);
        if (now - a->t_sat >= per * 1000u || a->t_sat == 0) {
            a->t_sat = now ? now : 1;
            telem_t t;
            uint8_t b[TELEM_LEN];
            build_telem(a, &t, true);
            telem_pack(&t, b);
            iridium_send(&a->ird, b, TELEM_LEN, now);
        }
    }
    if (now - a->t_log >= LOG_PERIOD_MS) {
        a->t_log = now;
        telem_t t;
        uint8_t b[TELEM_LEN];
        build_telem(a, &t, false);
        a->telem_seq--;   /* log records share the beacon's sequence space */
        telem_pack(&t, b);
        board_log_append(b, TELEM_LEN);
    }
    power_step(a, now);
    a->t_tick_prev = now;
    return a->pwr.sleep_ms;
}
