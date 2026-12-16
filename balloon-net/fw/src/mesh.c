#include "mesh.h"

#include "board.h"
#include "telemetry.h"

static uint32_t g_unix;   /* wall clock for neighbour ages, set by the app each tick */

void mesh_note_time(mesh_t *m, uint32_t now_unix) { (void)m; g_unix = now_unix; }

uint32_t lora_toa_ms(size_t pl, unsigned preamble) {
    /* Semtech AN1200.13: SF10, BW 125 kHz, CR 4/5, explicit header, CRC on, LDRO off */
    const float tsym = 1024.0f / 125.0f;   /* ms */
    float num = 8.0f * (float)pl - 4.0f * 10 + 28 + 16;
    float sym = num > 0 ? (float)(int)((num + 4.0f * 10 - 1) / (4.0f * 10)) * 5.0f : 0;
    return (uint32_t)(((float)preamble + 4.25f) * tsym + (8 + sym) * tsym + 0.5f);
}

void mesh_init(mesh_t *m, uint16_t id) {
    memset(m, 0, sizeof *m);
    m->my_id = id;
    m->preamble = PREAMBLE_DAY;
}

void mesh_set_night(mesh_t *m, bool night) {
    uint16_t p = night ? PREAMBLE_NIGHT : PREAMBLE_DAY;
    if (p == m->preamble) return;
    m->preamble = p;
    board_radio_mode(night);
}

static bool seen(mesh_t *m, uint16_t src, uint16_t seq) {
    for (int i = 0; i < MESH_DUP; i++)
        if (m->dup[i].src == src && m->dup[i].seq == seq && src) return true;
    m->dup[m->dup_i].src = src;
    m->dup[m->dup_i].seq = seq;
    m->dup_i = (uint8_t)((m->dup_i + 1) % MESH_DUP);
    return false;
}

static bool budget(mesh_t *m, size_t n, uint32_t now) {
    if (now - m->air_window_start >= 3600000u) { m->air_window_start = now; m->air_used_ms = 0; }
    uint32_t t = lora_toa_ms(n, m->preamble);
    if (m->air_used_ms + t > MESH_AIRTIME_MS_PER_H) return false;
    m->air_used_ms += t;
    return true;
}

bool mesh_send(mesh_t *m, uint8_t type, const uint8_t *payload, size_t n, uint32_t now) {
    if (n + MESH_HDR > MESH_MAX) return false;
    uint8_t p[MESH_MAX];
    p[0] = MESH_MAGIC; p[1] = type; p[2] = MESH_TTL;
    put_u16(p + 3, m->my_id);
    put_u16(p + 5, ++m->seq);
    memcpy(p + MESH_HDR, payload, n);
    seen(m, m->my_id, m->seq);
    if (!budget(m, n + MESH_HDR, now)) { m->dropped_budget++; return false; }
    return board_radio_send(p, n + MESH_HDR);
}

static void note_neighbour(mesh_t *m, uint16_t id, const uint8_t *pl, size_t n) {
    telem_t t;
    if (n < TELEM_LEN || !telem_unpack(pl, &t)) return;
    int slot = 0;
    for (int i = 0; i < MESH_NB; i++) {
        if (m->nb[i].id == id) { slot = i; break; }
        if (m->nb[i].t < m->nb[slot].t) slot = i;   /* else the oldest */
    }
    m->nb[slot] = (mesh_nb_t){id, t.lat, t.lon, t.alt_m, g_unix, false};
}

void mesh_poll(mesh_t *m, uint32_t now, float my_lat, float my_lon) {
    (void)my_lat; (void)my_lon;
    uint8_t p[MESH_MAX];
    int16_t rssi;
    int n;
    while ((n = board_radio_recv(p, sizeof p, &rssi)) > 0) {
        if (n < MESH_HDR || p[0] != MESH_MAGIC) continue;
        uint16_t src = get_u16(p + 3), seq = get_u16(p + 5);
        if (src == m->my_id || seen(m, src, seq)) continue;
        if (p[1] == MESH_TELEM) note_neighbour(m, src, p + MESH_HDR, (size_t)n - MESH_HDR);
        if (p[1] == MESH_CMD && (size_t)n - MESH_HDR <= sizeof m->cmd) {
            memcpy(m->cmd, p + MESH_HDR, (size_t)n - MESH_HDR);
            m->cmd_len = (uint8_t)(n - MESH_HDR);
            m->cmd_ready = true;
        }
        if (p[2] > 0 && m->q_len == 0) {   /* flood on, after a random 0.5-3 s so neighbours don't collide */
            memcpy(m->q, p, (size_t)n);
            m->q[2]--;
            m->q_len = (uint8_t)n;
            m->q_at = now + 500u + board_random() % 2500u;
        }
    }
    if (m->q_len && (int32_t)(now - m->q_at) >= 0) {
        if (budget(m, m->q_len, now) && board_radio_send(m->q, m->q_len)) m->relayed++;
        else m->dropped_budget++;
        m->q_len = 0;
    }
}

int mesh_take_neighbours(mesh_t *m, uint32_t now_unix, mesh_nb_t out[2]) {
    int k = 0;
    for (int pass = 0; pass < 2 && k < 2; pass++)
        for (int i = 0; i < MESH_NB && k < 2; i++) {
            mesh_nb_t *b = &m->nb[i];
            if (!b->id || now_unix - b->t > 1800u) continue;
            if (pass == 0 && b->reported) continue;   /* fresh ones first, then repeats */
            bool dup = k == 1 && out[0].id == b->id;
            if (dup) continue;
            out[k++] = *b;
            b->reported = true;
        }
    return k;
}
