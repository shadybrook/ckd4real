#include "actuators.h"

#include "board.h"

static int drivers_in_use;

static void drv_claim(void) { if (drivers_in_use++ == 0) board_drv_sleep(false); }
static void drv_release(void) { if (drivers_in_use > 0 && --drivers_in_use == 0) board_drv_sleep(true); }

/* ---------------------------------------------------------------- doser */
void doser_start(doser_t *d, int pockets, uint32_t now) {
    if (d->st == ACT_BUSY || pockets <= 0) return;
    d->st = ACT_BUSY;
    d->want = pockets;
    d->got = 0;
    d->jams = 0;
    d->reversing = false;
    d->pulses0 = board_doser_pulses();
    d->t_last_pulse = now;
    drv_claim();
    board_motor(MOTOR_DOSER, +1);
}

static void doser_finish(doser_t *d, act_state_t st) {
    board_motor(MOTOR_DOSER, 0);
    drv_release();
    d->total_pockets += (uint32_t)d->got;
    if (st == ACT_FAULT) d->faults++;
    d->st = st;
}

void doser_poll(doser_t *d, uint32_t now) {
    if (d->st != ACT_BUSY) return;
    if (d->reversing) {   /* jog back to free a jammed grain, then try again */
        if (now - d->t_reverse >= DOSER_REVERSE_MS) {
            d->reversing = false;
            d->t_last_pulse = now;
            d->pulses0 = board_doser_pulses() - (uint32_t)d->got;
            board_motor(MOTOR_DOSER, +1);
        }
        return;
    }
    int got = (int)(board_doser_pulses() - d->pulses0);
    if (got > d->got) { d->got = got; d->t_last_pulse = now; }
    if (d->got >= d->want) { doser_finish(d, ACT_DONE); return; }
    if (now - d->t_last_pulse > DOSER_POCKET_TIMEOUT_MS) {
        if (++d->jams > DOSER_MAX_JAMS) { doser_finish(d, ACT_FAULT); return; }
        d->reversing = true;
        d->t_reverse = now;
        board_motor(MOTOR_DOSER, -1);
    }
}

/* ---------------------------------------------------------------- valve */
/* The rotor turns +60 deg to open and back -60 deg to close, so it always closes onto the one
 * position the magnet marks (cad/valve.py: magnet at 0 deg under the hall). */
void valve_start(valve_t *v, uint32_t hold_ms, uint32_t now) {
    if (v->st == ACT_BUSY) return;
    v->st = ACT_BUSY;
    v->phase = V_OPENING;
    v->t_phase = now;
    v->hold_ms = hold_ms;
    v->retries = 0;
    drv_claim();
    board_motor(MOTOR_VALVE, +1);
}

void valve_poll(valve_t *v, uint32_t now) {
    if (v->st != ACT_BUSY) return;
    uint32_t dt = now - v->t_phase;
    switch (v->phase) {
    case V_OPENING:
        if (dt >= VALVE_OPEN_MS) {
            board_motor(MOTOR_VALVE, 0);
            if (board_valve_closed()) {   /* never left the closed position: stalled or broken */
                drv_release();
                v->faults++;
                v->st = ACT_FAULT;
                return;
            }
            v->phase = V_HOLD;
            v->t_phase = now;
            v->vented_since_ceiling = true;
        }
        break;
    case V_HOLD:
        if (dt >= v->hold_ms) {
            v->open_ms_total += v->hold_ms;
            board_motor(MOTOR_VALVE, -1);
            v->phase = V_CLOSING;
            v->t_phase = now;
        }
        break;
    case V_CLOSING:
        if (board_valve_closed()) {
            board_motor(MOTOR_VALVE, 0);
            drv_release();
            v->st = ACT_DONE;
        } else if (dt >= VALVE_CLOSE_TIMEOUT_MS) {
            /* overshoot or a grain in the gap: nudge forward, then try closing again */
            board_motor(MOTOR_VALVE, +1);
            v->phase = V_RETRY;
            v->t_phase = now;
        }
        break;
    case V_RETRY:
        if (dt >= 200u) {
            if (++v->retries > 3) {   /* stuck open: the balloon will sink; the ground decides */
                board_motor(MOTOR_VALVE, 0);
                drv_release();
                v->faults++;
                v->st = ACT_FAULT;
                return;
            }
            board_motor(MOTOR_VALVE, -1);
            v->phase = V_CLOSING;
            v->t_phase = now;
        }
        break;
    }
}

bool valve_selftest(valve_t *v) {
    if (!board_valve_closed()) return false;
    uint32_t t = board_millis();
    valve_start(v, 500, t);
    while (v->st == ACT_BUSY && board_millis() - t < 5000u) {
        valve_poll(v, board_millis());
        board_watchdog_kick();
    }
    bool ok = v->st == ACT_DONE && board_valve_closed();
    v->st = ACT_IDLE;
    v->vented_since_ceiling = false;
    v->open_ms_total = 0;
    return ok;
}
