/* Unit tests for the flight-board core. Build and run: make -C fw test */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "../hal/sim/sim.h"
#include "../src/actuators.h"
#include "../src/board.h"
#include "../src/control.h"
#include "../src/geofence.h"
#include "../src/gnss.h"
#include "../src/iridium.h"
#include "../src/mesh.h"
#include "../src/sand.h"
#include "../src/sha256.h"
#include "../src/telemetry.h"

static int fails, checks;
#define CHECK(c, ...) do { checks++; if (!(c)) { fails++; printf("FAIL %s:%d: ", __FILE__, __LINE__); printf(__VA_ARGS__); printf("\n"); } } while (0)

static void hex(const uint8_t *d, int n, char *out) { for (int i = 0; i < n; i++) snprintf(out + 2 * i, 3, "%02x", d[i]); }

static void test_sha(void) {
    uint8_t h[32];
    char s[65];
    sha256_t c;
    sha256_init(&c); sha256_update(&c, (const uint8_t *)"abc", 3); sha256_final(&c, h);
    hex(h, 32, s);
    CHECK(!strcmp(s, "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"), "sha256(abc) = %s", s);
    const char *msg = "what do ya want for nothing?";
    hmac_sha256((const uint8_t *)"Jefe", 4, (const uint8_t *)msg, strlen(msg), h);
    hex(h, 32, s);
    CHECK(!strcmp(s, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"), "RFC 4231 case 2 = %s", s);
}

static void feed(gnss_t *g, const char *body, uint32_t ms) {
    uint8_t ck = 0;
    for (const char *p = body; *p; p++) ck ^= (uint8_t)*p;
    char line[128];
    snprintf(line, sizeof line, "$%s*%02X\r\n", body, ck);
    for (char *p = line; *p; p++) gnss_feed(g, *p, ms);
}

static void test_gnss(void) {
    gnss_t g;
    gnss_init(&g);
    feed(&g, "GNRMC,063015.00,A,1906.00000,N,07252.80000,E,0.0,0.0,150126,,,A", 0);
    feed(&g, "GNGGA,063015.00,1906.00000,N,07252.80000,E,1,09,0.9,18512.4,M,0.0,M,,", 0);
    CHECK(g.fix.valid, "fix valid");
    CHECK(fabsf(g.fix.lat - 19.1f) < 1e-5f && fabsf(g.fix.lon - 72.88f) < 1e-5f, "lat %f lon %f", g.fix.lat, g.fix.lon);
    CHECK(fabsf(g.fix.alt_m - 18512.4f) < 0.1f, "alt %f", g.fix.alt_m);
    CHECK(g.fix.unix == 1768458615u, "unix %u", g.fix.unix);   /* 2026-01-15 06:30:15 UTC */
    gnss_feed(&g, '$', 0);
    const char *bad = "GNGGA,063016.00,1906.00000,N,07252.80000,E,1,09,0.9,99999.0,M,0.0,M,,*00\r\n";
    for (const char *p = bad + 1; *p; p++) gnss_feed(&g, *p, 1000);
    CHECK(fabsf(g.fix.alt_m - 18512.4f) < 0.1f, "bad checksum ignored");
    uint8_t cmd[32];
    size_t n = gnss_airborne_cmd(false, cmd);
    CHECK(n > 8 && !memcmp(cmd, "$PCAS11,5*", 10), "PCAS11 command");
    n = gnss_airborne_cmd(true, cmd);
    CHECK(n == 17 && cmd[0] == 0xB5 && cmd[1] == 0x62, "UBX VALSET length %zu", n);
}

static void test_fence(void) {
    /* expected values from sim/geo.py (fw/tools/gen_fence.py builds the same polygon) */
    struct { const char *name; float lat, lon; fence_t want; float db_km, dc_km; } c[] = {
        {"mumbai", 19.1f, 72.88f, FENCE_OK, 643, 8}, {"nagpur", 21.1f, 79.05f, FENCE_OK, 806, 592},
        {"near bangladesh", 23.5f, 88.0f, FENCE_BORDER, 85, 196}, {"far arabian sea", 15.0f, 66.0f, FENCE_SEA, 980, 822},
        {"near arabian sea", 18.5f, 71.5f, FENCE_OK, 645, 147}, {"delhi", 28.6f, 77.2f, FENCE_OK, 284, 918},
        {"nepal edge", 27.5f, 83.5f, FENCE_BORDER, 15, 761}};
    for (size_t i = 0; i < sizeof c / sizeof c[0]; i++) {
        float db, dc;
        fence_distances(c[i].lat, c[i].lon, &db, &dc);
        CHECK(fence_check(c[i].lat, c[i].lon) == c[i].want, "%s: fence %d", c[i].name, fence_check(c[i].lat, c[i].lon));
        CHECK(fabsf(db / 1e3f - c[i].db_km) < 2 && fabsf(dc / 1e3f - c[i].dc_km) < 2, "%s: %f %f km", c[i].name, db / 1e3f, dc / 1e3f);
    }
}

static void test_telemetry(void) {
    telem_t t = {0}, u;
    t.seq = 513; t.unix = EPOCH_2026 + 60u * 20000u; t.lat = 21.1234567f; t.lon = 79.0543210f; t.alt_m = 19234;
    t.vz_mps = -0.42f; t.sand_q05 = 143; t.sand_med = 151; t.vbat_mv = 3870; t.vsol_mv = 5120; t.temp_c = -31;
    t.flags = TF_RESERVE | TF_BRIDGE; t.band_lo = 18500; t.band_hi = 20000; t.relayed = 77; t.state = 2;
    t.nb[0] = (neighbour_t){0x0203, 22.5f, 83.25f, 12100, true};
    uint8_t b[TELEM_LEN];
    telem_pack(&t, b);
    CHECK(telem_unpack(b, &u), "unpack");
    CHECK(u.seq == 513 && u.unix == t.unix && fabsf(u.lat - t.lat) < 2e-6f && fabsf(u.lon - t.lon) < 2e-6f, "position");
    CHECK(u.alt_m == 19234 && fabsf(u.vz_mps + 0.42f) < 0.006f && u.sand_q05 == 143 && u.flags == t.flags, "fields");
    CHECK(u.nb[0].used && u.nb[0].id == 0x0203 && fabsf(u.nb[0].lon - 83.25f) < 2e-5f && !u.nb[1].used, "neighbour");
    CHECK(u.band_lo == 18500 && u.band_hi == 20000 && u.state == 2 && u.relayed == 77, "band/state");
}

static void test_commands(void) {
    const uint8_t *key = sim_key();
    cmd_t c = {CMD_SET_BAND, 10, 0x0101, {160, 195, 15}, 3}, out;
    uint8_t w[64];
    size_t n = cmd_encode(&c, key, w);
    uint16_t last = 9;
    CHECK(cmd_decode(w, n, key, 0x0101, &last, &out) && out.type == CMD_SET_BAND && out.args[1] == 195 && last == 10, "valid");
    CHECK(!cmd_decode(w, n, key, 0x0101, &last, &out), "replay rejected");
    c.seq = 11;
    n = cmd_encode(&c, key, w);
    w[6] ^= 1;
    CHECK(!cmd_decode(w, n, key, 0x0101, &last, &out), "tampered rejected");
    n = cmd_encode(&c, key, w);
    CHECK(!cmd_decode(w, n, key, 0x0202, &last, &out), "other balloon rejected");
    uint8_t wrong[32] = {0};
    CHECK(!cmd_decode(w, n, wrong, 0x0101, &last, &out), "wrong key rejected");
    c.target = 0xFFFF;
    n = cmd_encode(&c, key, w);
    CHECK(cmd_decode(w, n, key, 0x0101, &last, &out), "broadcast accepted");
}

static double gauss(void) {
    double u1 = (rand() + 1.0) / (RAND_MAX + 2.0), u2 = (rand() + 1.0) / (RAND_MAX + 2.0);
    return sqrt(-2 * log(u1)) * cos(2 * M_PI * u2);
}

/* The sim_estimate "damp" case: the flight sand packs 12 % lighter than the bench said. */
static void test_sand(void) {
    static sand_t s;
    srand(3);
    sand_init(&s, 250, 643, 0.62f, 77);
    double truth = 250;
    for (int k = 0; k < 60; k++) {
        double dm = 0;
        for (int j = 0; j < 4; j++) dm += 0.62 * 0.88 * (truth - dm > 15 ? 1 : (truth - dm) / 15) * (1 + 0.04 * gauss());
        truth -= dm;
        sand_dose(&s, 4, true, (float)(dm + gauss()));
    }
    sand_summary_t o = sand_summary(&s);
    CHECK(fabs(o.mean - truth) < 8 && fabs(s.counted_left - truth) > 15, "damp: est %.1f counts %.1f truth %.1f",
          o.mean, s.counted_left, truth);
    CHECK(o.q05 <= truth + 2 && o.q95 >= truth - 2, "damp: truth %.1f inside [%.1f, %.1f]", truth, o.q05, o.q95);
    CHECK(fabsf(o.bias - 0.88f) < 0.05f, "bias %.3f", o.bias);
    /* a bridged hopper: pockets turn, nothing falls, the dose response sees nothing */
    for (int k = 0; k < 4; k++) sand_dose(&s, 4, true, (float)gauss());
    o = sand_summary(&s);
    CHECK(o.p_blocked > 0.8f, "bridge detected: p %.2f", o.p_blocked);
}

static void test_control(void) {
    control_t c;
    control_init(&c, 18500, 20000, 15600);
    control_out_t o = control_step(&c, 1000, 12000, 3.0f, true, 200, 20, 0.62f, 0.2f);
    CHECK(!o.vent_ms && !o.pockets && !c.reached_float, "ascent: hands off");
    o = control_step(&c, 2000, 20400, 1.5f, true, 200, 20, 0.62f, 0.2f);
    CHECK(c.reached_float && o.vent_ms == 15000, "above target and rising: vent %u", o.vent_ms);
    o = control_step(&c, 2060, 18600, -1.5f, true, 200, 20, 0.62f, 0.2f);
    CHECK(!o.pockets, "drop locked out 20 min after a vent");
    o = control_step(&c, 2000 + 1300, 18600, -1.5f, true, 200, 20, 0.62f, 0.2f);
    CHECK(o.pockets == 5, "sinking: dose %d pockets (15 s x 0.2 g/s / 0.62 g)", o.pockets);
    o = control_step(&c, 9000, 18600, -1.5f, true, 15, 20, 0.62f, 0.2f);
    CHECK(!o.pockets, "reserve reached: no steering dose");
    o = control_step(&c, 9100, 15400, -0.5f, true, 15, 20, 0.62f, 0.2f);
    CHECK(o.pockets > 0, "below the safe floor: dose from the reserve");
    o = control_step(&c, 9200, 15400, -0.5f, true, 0, 20, 0.62f, 0.2f);
    CHECK(o.below_floor, "no sand at all below the floor");
    c.avoid_lo = 18000; c.avoid_hi = 19800; c.avoid_until = 20000;
    CHECK(fabsf(control_target(&c, 10000) - 20000) < 1, "avoid band pushes the target up: %f", control_target(&c, 10000));
}

static void test_actuators(void) {
    sim_reset_tier_h();
    doser_t d = {0};
    doser_start(&d, 4, board_millis());
    while (d.st == ACT_BUSY) { sim_advance(100); doser_poll(&d, board_millis()); }
    CHECK(d.st == ACT_DONE && d.got == 4 && fabs(SIM.sand_dropped_g - 2.48) < 0.01, "4 pockets: %d, %.2f g", d.got, SIM.sand_dropped_g);
    SIM.jammed = true;
    doser_start(&d, 4, board_millis());
    while (d.st == ACT_BUSY) { sim_advance(100); doser_poll(&d, board_millis()); }
    CHECK(d.st == ACT_FAULT && d.got == 0, "jam -> fault after %d tries", d.jams);
    SIM.jammed = false;
    valve_t v = {0};
    CHECK(valve_selftest(&v), "valve self test");
    valve_start(&v, 2000, board_millis());
    while (v.st == ACT_BUSY) { sim_advance(50); valve_poll(&v, board_millis()); }
    CHECK(v.st == ACT_DONE && board_valve_closed(), "valve open 2 s and closed again");
    SIM.valve_deg = 60; SIM.valve_stuck = true;
    valve_start(&v, 100, board_millis());
    while (v.st == ACT_BUSY) { sim_advance(50); valve_poll(&v, board_millis()); }
    CHECK(v.st == ACT_FAULT, "stuck valve reported");
}

static void test_iridium(void) {
    sim_reset_tier_h();
    iridium_t s;
    iridium_init(&s);
    cmd_t c = {CMD_SAFE_ALT, 5, 0x0101, {160}, 1};
    SIM.mt_len = (int)cmd_encode(&c, sim_key(), SIM.mt);
    uint8_t mo[TELEM_LEN];
    for (int i = 0; i < TELEM_LEN; i++) mo[i] = (uint8_t)(i * 3);
    CHECK(iridium_send(&s, mo, TELEM_LEN, board_millis()), "session starts");
    while (iridium_busy(&s)) { sim_advance(100); iridium_poll(&s, board_millis()); }
    CHECK(s.mo_ok == 1 && SIM.last_mo_len == TELEM_LEN && !memcmp(SIM.last_mo, mo, TELEM_LEN), "MO delivered");
    CHECK(s.mt_ready && s.mt_len == 10 && !SIM.sat_on, "MT received (%d bytes), modem off", s.mt_len);
    SIM.sat_fail = true;
    iridium_send(&s, mo, TELEM_LEN, board_millis());
    while (iridium_busy(&s)) { sim_advance(100); iridium_poll(&s, board_millis()); }
    CHECK(s.failures == 1 && SIM.sbdix_count == 1 + IRD_MAX_ATTEMPTS, "no satellite: %d tries then give up", SIM.sbdix_count - 1);
}

static void test_mesh(void) {
    sim_reset_tier_h();
    CHECK(abs((int)lora_toa_ms(57, PREAMBLE_DAY) - 657) <= 2, "time on air 57 B at SF10: %u ms", lora_toa_ms(57, PREAMBLE_DAY));
    CHECK(abs((int)lora_toa_ms(57, PREAMBLE_NIGHT) - 985) <= 2, "with the night preamble: %u ms", lora_toa_ms(57, PREAMBLE_NIGHT));
    mesh_t m;
    mesh_init(&m, 0x0101);
    uint8_t p[MESH_MAX] = {MESH_MAGIC, MESH_TELEM, 3, 0x02, 0x02, 0x09, 0x00};
    telem_t t = {0};
    t.lat = 22; t.lon = 84; t.alt_m = 11800;
    telem_pack(&t, p + MESH_HDR);
    memcpy(SIM.rx, p, MESH_HDR + TELEM_LEN);
    SIM.rx_len = MESH_HDR + TELEM_LEN;
    mesh_note_time(&m, 1000);
    mesh_poll(&m, board_millis(), 0, 0);
    int tx0 = SIM.radio_tx;
    sim_advance(4000);
    mesh_poll(&m, board_millis(), 0, 0);
    CHECK(SIM.radio_tx == tx0 + 1 && SIM.last_tx[2] == 2, "relayed once with ttl-1");
    memcpy(SIM.rx, p, MESH_HDR + TELEM_LEN);
    SIM.rx_len = MESH_HDR + TELEM_LEN;
    mesh_poll(&m, board_millis(), 0, 0);
    sim_advance(4000);
    mesh_poll(&m, board_millis(), 0, 0);
    CHECK(SIM.radio_tx == tx0 + 1, "duplicate not relayed");
    mesh_nb_t nb[2];
    CHECK(mesh_take_neighbours(&m, 1200, nb) == 1 && nb[0].id == 0x0202 && fabsf(nb[0].alt - 11800) < 1, "neighbour noted");
}

int main(void) {
    test_sha();
    test_gnss();
    test_fence();
    test_telemetry();
    test_commands();
    test_sand();
    test_control();
    test_actuators();
    test_iridium();
    test_mesh();
    printf("%d checks, %d failed\n", checks, fails);
    return fails != 0;
}
