/* Telemetry report (50 bytes = one Iridium credit; also the LoRa beacon payload) and signed commands.
 * Layout in docs/COMMS.md section 2. */
#ifndef FW_TELEMETRY_H
#define FW_TELEMETRY_H

#include "port.h"

#define TELEM_LEN 50
#define TELEM_VERSION 0x11
#define EPOCH_2026 1767225600u   /* 2026-01-01T00:00:00Z */

enum {   /* flags byte */
    TF_BRIDGE = 1, TF_RESERVE = 2, TF_VALVE_FAULT = 4, TF_GEOFENCE = 8, TF_LOW_BATT = 16,
    TF_DOSER_FAULT = 32, TF_NO_FIX = 64, TF_TERMINATED = 128
};

typedef struct {
    uint16_t id;
    float lat, lon, alt_m;
    bool used;
} neighbour_t;

typedef struct {
    uint16_t seq;
    uint32_t unix;
    float lat, lon, alt_m, vz_mps;
    float sand_q05, sand_med;
    uint16_t vbat_mv, vsol_mv;
    int8_t temp_c;
    uint8_t flags;
    float band_lo, band_hi;
    uint16_t relayed;
    neighbour_t nb[2];
    uint8_t state;
} telem_t;

void telem_pack(const telem_t *t, uint8_t out[TELEM_LEN]);
bool telem_unpack(const uint8_t in[TELEM_LEN], telem_t *t);

/* ------------------------------------------------------------------ commands */
enum {
    CMD_SET_BAND = 1,   /* lo_hm u8, hi_hm u8, effort x10 u8 */
    CMD_SAFE_ALT = 2,   /* hm u8 */
    CMD_AVOID = 3,      /* lo_hm u8, hi_hm u8, minutes u16 */
    CMD_VENT = 4,       /* seconds u8 */
    CMD_DOSE = 5,       /* pockets u8 */
    CMD_CEIL_RHO = 6,   /* analysis air density at the balloon, u16 in 1e-5 kg/m^3 (for the sand estimator) */
    CMD_RELAY = 7,      /* target id u16 + inner signed command: forwarded over LoRa */
    CMD_CUTDOWN = 8,    /* magic u32 0xC0DEDEAD */
};
#define CMD_MAC_LEN 4
#define CMD_MAX 40
#define CUTDOWN_MAGIC 0xC0DEDEADu

typedef struct {
    uint8_t type;
    uint16_t seq, target;
    uint8_t args[CMD_MAX];
    uint8_t nargs;
} cmd_t;

/* Wire: type u8 | seq u16 | target u16 | args | mac[4] = first 4 bytes of HMAC-SHA256(key, everything before). */
size_t cmd_encode(const cmd_t *c, const uint8_t key[32], uint8_t *out);
/* Checks length, target (this balloon or 0xFFFF), MAC and replay (seq > *last_seq). Updates *last_seq. */
bool cmd_decode(const uint8_t *in, size_t n, const uint8_t key[32], uint16_t my_id, uint16_t *last_seq, cmd_t *c);

#endif
