/* Sand doser (M1 + hall, one pulse per pocket) and vent valve (M2 + hall at the closed position).
 * Both are non-blocking: start a job, call *_poll() every tick (10-100 ms). */
#ifndef FW_ACTUATORS_H
#define FW_ACTUATORS_H

#include "port.h"

typedef enum { ACT_IDLE, ACT_BUSY, ACT_DONE, ACT_FAULT } act_state_t;

typedef struct {
    act_state_t st;
    int want, got;             /* pockets */
    uint32_t pulses0, t_last_pulse, t_reverse;
    uint8_t jams;
    bool reversing;
    uint32_t total_pockets, faults;
} doser_t;

void doser_start(doser_t *d, int pockets, uint32_t now);
void doser_poll(doser_t *d, uint32_t now);

typedef struct {
    act_state_t st;
    enum { V_OPENING, V_HOLD, V_CLOSING, V_RETRY } phase;
    uint32_t t_phase, hold_ms;
    uint8_t retries;
    uint32_t open_ms_total;
    bool vented_since_ceiling;
    uint32_t faults;
} valve_t;

#define VALVE_OPEN_MS 300u     /* 60 deg at ~30 rpm; calibrate per motor on the bench */
#define VALVE_CLOSE_TIMEOUT_MS 1500u
#define DOSER_POCKET_TIMEOUT_MS 6000u   /* 5-8 rpm, 4 pockets/rev -> one pulse every 1.9-3 s */
#define DOSER_REVERSE_MS 800u
#define DOSER_MAX_JAMS 3

void valve_start(valve_t *v, uint32_t hold_ms, uint32_t now);
void valve_poll(valve_t *v, uint32_t now);
/* Pre-launch self test: open, close, check the hall; returns false on fault (blocking, ~3 s). */
bool valve_selftest(valve_t *v);

#endif
