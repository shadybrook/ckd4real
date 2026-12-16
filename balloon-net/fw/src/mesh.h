/* LoRa mesh: flooding with TTL and a duplicate cache, a 1 % airtime budget, and a neighbour table that
 * shepherds copy into their Iridium reports. The radio itself is SubGHz_Phy on the STM32WL. */
#ifndef FW_MESH_H
#define FW_MESH_H

#include "port.h"

#define MESH_MAGIC 0xB7
#define MESH_HDR 7
#define MESH_MAX 64
#define MESH_TTL 4
#define MESH_DUP 32
#define MESH_NB 8
#define MESH_AIRTIME_MS_PER_H 36000u   /* 1 % duty cycle */

enum { MESH_TELEM = 1, MESH_USER = 2, MESH_CMD = 3 };

typedef struct { uint16_t id; float lat, lon, alt; uint32_t t; bool reported; } mesh_nb_t;

typedef struct {
    uint16_t my_id, seq;
    uint16_t preamble;        /* symbols, PREAMBLE_DAY or PREAMBLE_NIGHT (mesh_set_night) */
    struct { uint16_t src, seq; } dup[MESH_DUP];
    uint8_t dup_i;
    uint8_t q[MESH_MAX];      /* one pending relay */
    uint8_t q_len;
    uint32_t q_at;
    uint32_t air_used_ms, air_window_start;
    uint16_t relayed, dropped_budget;
    mesh_nb_t nb[MESH_NB];
    /* last received command payload (signed; verified by the caller) */
    uint8_t cmd[MESH_MAX];
    uint8_t cmd_len;
    bool cmd_ready;
} mesh_t;

#define PREAMBLE_DAY 8u
#define PREAMBLE_NIGHT 48u
uint32_t lora_toa_ms(size_t payload, unsigned preamble);   /* SF10, 125 kHz, CR 4/5, explicit header, CRC */
void mesh_init(mesh_t *m, uint16_t id);
void mesh_set_night(mesh_t *m, bool night);   /* long preamble + sniffing receiver; also sets the board's radio */
bool mesh_send(mesh_t *m, uint8_t type, const uint8_t *payload, size_t n, uint32_t now);
void mesh_poll(mesh_t *m, uint32_t now, float my_lat, float my_lon);
/* Copy up to two not-yet-reported neighbours heard in the last 30 min (Tier S report slots). */
int mesh_take_neighbours(mesh_t *m, uint32_t now_unix, mesh_nb_t out[2]);
void mesh_note_time(mesh_t *m, uint32_t now_unix);

#endif
