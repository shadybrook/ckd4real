#include "telemetry.h"

#include "sha256.h"

static uint8_t sat8(float v) { return (uint8_t)CLAMP(v + 0.5f, 0.0f, 255.0f); }

static int32_t roundi(float v) { return (int32_t)(v < 0 ? v - 0.5f : v + 0.5f); }

static void put_i24(uint8_t *p, int32_t v) { p[0] = (uint8_t)v; p[1] = (uint8_t)(v >> 8); p[2] = (uint8_t)(v >> 16); }

static int32_t get_i24(const uint8_t *p) {
    int32_t v = p[0] | (p[1] << 8) | (p[2] << 16);
    return (v & 0x800000) ? v - 0x1000000 : v;
}

/* lat/lon stored as i32 1e-7 deg: float in, so split into integer degrees + fraction to keep precision */
static int32_t e7(float deg) {
    int32_t whole = (int32_t)deg;
    return whole * 10000000 + roundi((deg - (float)whole) * 1e7f);
}

void telem_pack(const telem_t *t, uint8_t o[TELEM_LEN]) {
    memset(o, 0, TELEM_LEN);
    o[0] = TELEM_VERSION;
    put_u16(o + 1, t->seq);
    put_u32(o + 3, t->unix > EPOCH_2026 ? (t->unix - EPOCH_2026) / 60u : 0u);
    put_u32(o + 7, (uint32_t)e7(t->lat));
    put_u32(o + 11, (uint32_t)e7(t->lon));
    put_u16(o + 15, (uint16_t)CLAMP(t->alt_m, 0.0f, 65535.0f));
    put_u16(o + 17, (uint16_t)(int16_t)CLAMP(roundi(t->vz_mps * 100.0f), -32767, 32767));
    o[19] = sat8(t->sand_q05);
    o[20] = sat8(t->sand_med);
    put_u16(o + 21, t->vbat_mv);
    put_u16(o + 23, t->vsol_mv);
    o[25] = (uint8_t)t->temp_c;
    o[26] = t->flags;
    o[27] = sat8(t->band_lo / 100.0f);
    o[28] = sat8(t->band_hi / 100.0f);
    put_u16(o + 29, t->relayed);
    for (int k = 0; k < 2; k++) {   /* 9 bytes each: id, lat/lon in 1e-5 deg about 20N 80E, alt in 100 m */
        uint8_t *p = o + 31 + 9 * k;
        if (!t->nb[k].used) continue;
        put_u16(p, t->nb[k].id);
        put_i24(p + 2, roundi((t->nb[k].lat - 20.0f) * 1e5f));
        put_i24(p + 5, roundi((t->nb[k].lon - 80.0f) * 1e5f));
        p[8] = sat8(t->nb[k].alt_m / 100.0f);
    }
    o[49] = t->state;
}

bool telem_unpack(const uint8_t o[TELEM_LEN], telem_t *t) {
    if (o[0] != TELEM_VERSION) return false;
    memset(t, 0, sizeof *t);
    t->seq = get_u16(o + 1);
    t->unix = EPOCH_2026 + get_u32(o + 3) * 60u;
    int32_t la = (int32_t)get_u32(o + 7), lo = (int32_t)get_u32(o + 11);
    t->lat = (float)(la / 10000000) + (float)(la % 10000000) * 1e-7f;
    t->lon = (float)(lo / 10000000) + (float)(lo % 10000000) * 1e-7f;
    t->alt_m = get_u16(o + 15);
    t->vz_mps = (float)(int16_t)get_u16(o + 17) / 100.0f;
    t->sand_q05 = o[19];
    t->sand_med = o[20];
    t->vbat_mv = get_u16(o + 21);
    t->vsol_mv = get_u16(o + 23);
    t->temp_c = (int8_t)o[25];
    t->flags = o[26];
    t->band_lo = o[27] * 100.0f;
    t->band_hi = o[28] * 100.0f;
    t->relayed = get_u16(o + 29);
    for (int k = 0; k < 2; k++) {
        const uint8_t *p = o + 31 + 9 * k;
        t->nb[k].id = get_u16(p);
        t->nb[k].used = t->nb[k].id != 0;
        t->nb[k].lat = 20.0f + (float)get_i24(p + 2) * 1e-5f;
        t->nb[k].lon = 80.0f + (float)get_i24(p + 5) * 1e-5f;
        t->nb[k].alt_m = p[8] * 100.0f;
    }
    t->state = o[49];
    return true;
}

size_t cmd_encode(const cmd_t *c, const uint8_t key[32], uint8_t *out) {
    size_t n = 0;
    out[n++] = c->type;
    put_u16(out + n, c->seq); n += 2;
    put_u16(out + n, c->target); n += 2;
    memcpy(out + n, c->args, c->nargs); n += c->nargs;
    uint8_t mac[32];
    hmac_sha256(key, 32, out, n, mac);
    memcpy(out + n, mac, CMD_MAC_LEN);
    return n + CMD_MAC_LEN;
}

bool cmd_decode(const uint8_t *in, size_t n, const uint8_t key[32], uint16_t my_id, uint16_t *last_seq, cmd_t *c) {
    if (n < 5 + CMD_MAC_LEN || n > 5 + CMD_MAX + CMD_MAC_LEN) return false;
    uint8_t mac[32];
    hmac_sha256(key, 32, in, n - CMD_MAC_LEN, mac);
    uint8_t diff = 0;   /* constant-time compare */
    for (int i = 0; i < CMD_MAC_LEN; i++) diff |= (uint8_t)(mac[i] ^ in[n - CMD_MAC_LEN + i]);
    if (diff) return false;
    c->type = in[0];
    c->seq = get_u16(in + 1);
    c->target = get_u16(in + 3);
    if (c->target != my_id && c->target != 0xFFFF) return false;
    if ((int16_t)(c->seq - *last_seq) <= 0) return false;   /* replay or stale (wraps at 65536) */
    c->nargs = (uint8_t)(n - 5 - CMD_MAC_LEN);
    memcpy(c->args, in + 5, c->nargs);
    *last_seq = c->seq;
    return true;
}
