"""ESC / all-in-one / FC board temperature by board size. Generalises model/esc_thermal.py (this folder holds an unchanged
copy, imported as et) to any board side. The loss model, FET data, R_WIRES, h, R_SPREAD and the 110 C gate are the model's.

    python3 gens/limits/size_thermal.py            # prints tables, writes gens/limits/size_thermal_result.json

What is generalised (nothing else is touched):
  A_BOARD   one face, side^2 (pair ESC: the FC shadows the top face, as in the model); all-in-one: see `faces`
  C_BOARD   side^2, coverage below
  coverage  measured on gens/esc3/fin (facts_esc46.json). The holes in the copper (via clearances, pads, tracks) come from the
            same parts and nets at any size, so the VOID AREA is kept constant: void share grows as 46^2 / side^2
  R_COPPER  the model's five items: shunt and via counts unchanged; plane spreading recomputed (nearest FET at 19.2 mm x side/46,
            coverage as above). Phase path unchanged (same 3.1 mm FET pitch).
Checked: side 46.1 with the model's own coverage reproduces model/esc_worst_result_esc.json (98.1 / 98.1, 96.3 / 97.5).
"""
import json, math, os, sys
os.environ["BC46_PART"] = "esc"
H = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, H)
import esc_thermal as et
import power_budget as pb

TA, GATE, V4 = et.T_AMB, 110.0, 14.8
F4 = dict(et.FETS["SiZ340DT"], r_hs=9.5e-3, r_ls=5.1e-3, qrr=30e-9)          # esc_worst.WORST (max RDS(on) at 10 V)
F2 = dict(F4, r_hs=13.7e-3, r_ls=7.0e-3)                                     # esc_worst.WORST_2S (max at 4.5 V)
TYP = et.FETS["SiZ340DT"]
CASES = {"4S": (F4, 14.8), "3S": (F4, 11.1), "2S": (F2, 14.8)}               # 2S keeps the model's pessimistic 14.8 V switching
COVER_MODEL = dict(et.COVER)
f = json.load(open(H + "/facts_esc46.json"))["cover"]
COVER_FIN = {k.replace(".Cu", ""): v[1] for k, v in f.items()}               # all copper, for mass and heat capacity
COVER_FINZ = {k.replace(".Cu", ""): v[0] for k, v in f.items()}              # pours only, for plane resistance


def cover_at(c, side):
    return {k: max(0.05, 1 - (1 - v) * 46.1 ** 2 / side ** 2) for k, v in c.items()}


def r_copper(side, cz, vbat=("In3", "In4"), gnd=("In1", "In2")):
    rs = lambda lay: et._sheet(et.T_IN) / sum(cz[l] for l in lay)
    sp = math.log(19.2 * side / 46.1 / 2.0) / math.pi
    parts = dict(et.R_PARTS)
    k = [k for k in parts if k.startswith("plane spreading")][0]
    parts[k] = 4 * et._hot * (rs(vbat) + rs(gnd)) * sp
    return sum(parts.values()), parts[k]


def c_board(side, cm, nlay=6):
    a = (side * 1e-3) ** 2
    cu = et.T_OUT * (cm["F"] + cm["B"]) + et.T_IN * sum(v for k, v in cm.items() if k.startswith("In"))
    return a * 1.6e-3 * 1.85e6 * 1.15 + a * cu * 8.96e6 * 0.385 + 2.0


class Board:
    def __init__(s, side, kind="esc", faces=1.0, h=60.0, rw=12.0, wire_dt=0.0, fixed=None, cover=None, coverz=None, h_len=False,
                 vbat=("In3", "In4"), gnd=("In1", "In2"), h_top=0.0, ta=TA, rspread=None, rcu=None):
        s.side = side
        cm, cz = cover_at(cover or COVER_FIN, side), cover_at(coverz or COVER_FINZ, side)
        if cover is COVER_MODEL: cz = cm
        s.rcu, s.rpl = r_copper(side, cz, vbat, gnd)
        if rcu is not None: s.rcu = rcu
        s.c = c_board(side, cm)
        a = (side * 1e-3) ** 2
        s.h = h * math.sqrt(46.1 / side) if h_len else h          # laminar plate: h ~ L^-0.5 at a fixed air speed
        s.ga = s.h * a * faces + h_top * a
        s.gw, s.wdt, s.ta = 1.0 / rw, wire_dt, ta
        s.fixed = et.FIXED["vtx_200mW"] if fixed is None else fixed
        s.rs = et.R_SPREAD if rspread is None else rspread

    def tb(s, p, wd):                                              # wire branch sinks to ambient + the wire's own rise
        return s.ta + (p + s.gw * wd) / (s.ga + s.gw)

    def loss(s, fet, v, i, d):
        hold, et.R_COPPER = et.R_COPPER, s.rcu
        pf, pc = et.motor_loss(fet, i, v, d)
        et.R_COPPER = hold
        return pf, pc

    def steady(s, fet, v, i, d=1.0):
        pf, pc = s.loss(fet, v, i, d)
        p = 4 * (pf + pc) + s.fixed
        b = s.tb(p, s.wdt * (i / 10.0) ** 2)
        return p, b, b + pf / 3 * s.rs

    def burst(s, fet, v, i, secs=4.0):
        _, b0, _ = s.steady(fet, v, 8.0, 0.6)
        p, b1, tj1 = s.steady(fet, v, i, 1.0)
        tau = s.c / (s.ga + s.gw)
        return tj1 - (b1 - b0) * math.exp(-secs / tau)

    def imax(s, fet, v, fn):
        lo, hi = 0.0, 40.0
        for _ in range(50):
            m = (lo + hi) / 2
            lo, hi = (m, hi) if fn(m) <= GATE else (lo, m)
        return lo

    def row(s):
        out = {"R_board": 1 / (s.ga + s.gw), "R_copper_mOhm": s.rcu * 1e3, "plane_mOhm": s.rpl * 1e3, "C": s.c,
               "tau_s": s.c / (s.ga + s.gw), "fixed_W": s.fixed}
        for k, (fet, v) in CASES.items():
            p, b, tj = s.steady(fet, v, 10.0)
            out[k] = {"P10": p, "board10": b, "tj10": tj, "tj15_4s": s.burst(fet, v, 15.0),
                      "imax_cont": s.imax(fet, v, lambda i: s.steady(fet, v, i)[2]),
                      "imax_4s": s.imax(fet, v, lambda i: s.burst(fet, v, i))}
        fet, v = CASES["2S"]
        out["2S"]["rated_8.5"], out["2S"]["rated_11_4s"] = s.steady(fet, v, 8.5)[2], s.burst(fet, v, 11.0)
        out["typ4S_tj10"] = s.steady(TYP, V4, 10.0)[2]
        return out


def wires(v, i=10.0):
    """Physical check of R_WIRES = 12: every lead as an infinite fin (2 x 14 AWG battery, 12 x 22 AWG motor), silicone insulation
    k 0.2, cylinder in cross-flow (Churchill-Bernstein) + 7 W/m2K radiation. Returns (R to ambient, equivalent wire rise K)."""
    nu_a, k_a, pr = 1.75e-5, 0.0273, 0.71
    G = Gdt = 0.0
    for n, od, acu, dcu, cur in ((2, 2.9e-3, 2.08e-6, 1.85e-3, 4 * i), (12, 1.3e-3, 0.326e-6, 0.76e-3, i * math.sqrt(2 / 3))):
        re = max(v, 0.3) * od / nu_a
        nu = 0.3 + 0.62 * re ** .5 * pr ** (1 / 3) / (1 + (0.4 / pr) ** (2 / 3)) ** .25 * (1 + (re / 282000) ** .625) ** .8
        hh = nu * k_a / od + 7
        g_len = 1 / (math.log(od / dcu) / (2 * math.pi * 0.2) + 1 / (hh * math.pi * od))      # W/m K, copper to air
        g = math.sqrt(g_len * 390 * acu)
        dt = cur ** 2 * 1.72e-8 * 1.2 / acu / g_len
        G += n * g; Gdt += n * g * dt
    return 1 / G, Gdt / G


def h_plate(v, side):   # laminar flat plate average + radiation (epsilon 0.9 near 340 K)
    L = side * 1e-3
    return 0.664 * math.sqrt(v * L / 1.75e-5) * 0.71 ** (1 / 3) * 0.0273 / L + 7.0


R = lambda x, n=1: round(x, n)
if __name__ == "__main__":
    res = {}
    print("CHECK 46.1 mm, model coverage:", {k: (R(Board(46.1, cover=COVER_MODEL).row()[k][a])) for k, a in (("4S", "tj10"),)},
          "burst", R(Board(46.1, cover=COVER_MODEL).burst(F4, V4, 15)), "2S 8.5 / 11:", R(Board(46.1, cover=COVER_MODEL).row()["2S"]["rated_8.5"]),
          R(Board(46.1, cover=COVER_MODEL).row()["2S"]["rated_11_4s"]))
    SIZES = (46.1, 40.1, 36.1, 32.1)
    def table(tag, mk, sizes=SIZES):
        print("\n== " + tag)
        print("side  R_brd  Rcu  tau |  4S: board  Tj10  Tj15/4s  Imax  Imax4s | 3S Tj10 Tj15 Imax | 2S Tj10 Tj15 Imax Imax4s | typ 4S Tj10")
        for sd in sizes:
            r = mk(sd).row(); res.setdefault(tag, {})[str(sd)] = r
            a, b, c = r["4S"], r["3S"], r["2S"]
            print("%4.1f  %5.2f %5.2f %4.0f | %9.1f %5.1f %7.1f %6.2f %6.2f | %6.1f %6.1f %5.2f | %6.1f %6.1f %5.2f %5.2f | %6.1f" % (
                sd, r["R_board"], r["R_copper_mOhm"], r["tau_s"], a["board10"], a["tj10"], a["tj15_4s"], a["imax_cont"], a["imax_4s"],
                b["tj10"], b["tj15_4s"], b["imax_cont"], c["tj10"], c["tj15_4s"], c["imax_cont"], c["imax_4s"], r["typ4S_tj10"]))
    table("ESC of the pair, model assumptions (h 60, one face, R_WIRES 12)", lambda s: Board(s))
    table("ESC of the pair, h rises as side^-0.5 (same air speed)", lambda s: Board(s, h_len=True))
    table("ESC of the pair, no credit for board area at all but wires (h 60 -> 30)", lambda s: Board(s, h=30))
    # all-in-one: FC heat on the same copper, both faces in air (nothing above it) or one
    fx = pb.mode("vtx_200mW")["board_heat_W"] + 4 * et.V_BAT_MAX * et.I_DRV
    fx25 = pb.mode("vtx_25mW")["board_heat_W"] + 4 * et.V_BAT_MAX * et.I_DRV
    fxp = pb.mode("pit")["board_heat_W"] + 4 * et.V_BAT_MAX * et.I_DRV
    print("\nall-in-one fixed heat: 200 mW %.2f W, 25 mW %.2f W, pit %.2f W" % (fx, fx25, fxp))
    fa = {}
    for t in ("aio6L", "aio8L"):
        c = json.load(open(H + "/facts_%s.json" % t))["cover"]
        fa[t] = ({k.replace(".Cu", ""): v[1] for k, v in c.items()}, {k.replace(".Cu", ""): v[0] for k, v in c.items()})
    A6 = dict(vbat=("In4",), gnd=("In1",), cover=fa["aio6L"][0], coverz=fa["aio6L"][1])
    A8 = dict(vbat=("In4",), gnd=("In1", "In6"), cover=fa["aio8L"][0], coverz=fa["aio8L"][1])
    for tag, kw in (("6 L", A6), ("8 L", A8)):
        table("all-in-one %s, both faces h 60, VTX 200 mW" % tag, lambda s: Board(s, faces=2, fixed=fx, **kw), (46.1, 40.1, 36.1))
        table("all-in-one %s, one face h 60 (as the pair's ESC), VTX 200 mW" % tag, lambda s: Board(s, faces=1, fixed=fx, **kw), (46.1, 40.1, 36.1))
    table("all-in-one 8 L, both faces, VTX 25 mW", lambda s: Board(s, faces=2, fixed=fx25, **A8), (46.1,))
    table("all-in-one 8 L, both faces, VTX pit", lambda s: Board(s, faces=2, fixed=fxp, **A8), (46.1,))
    # sensitivity at 10 A, 4S max RDS
    print("\n== sensitivity: 4S Tj at 10 A / Imax continuous")
    sens = [("base", {}), ("air 3 m/s on the free face", 3), ("air 5 m/s", 5), ("air 10 m/s", 10), ("air 15 m/s", 15),
            ("h 15 (still air)", dict(h=15)), ("h 30", dict(h=30)), ("h 45", dict(h=45)), ("h 90", dict(h=90)),
            ("FC side gets h 15", dict(h_top=15)), ("FC side gets h 30", dict(h_top=30)),
            ("R_WIRES 8", dict(rw=8)), ("R_WIRES 18", dict(rw=18)), ("no wires (R 1e6)", dict(rw=1e6)),
            ("ambient 40 C", dict(ta=40)), ("ambient 20 C", dict(ta=20)), ("R_SPREAD 12", dict(rspread=12)), ("4S full, 16.8 V", "V")]
    print("%-34s" % "case" + "".join("  ESC %-9s" % s for s in SIZES) + "  AIO 8L 2-face  AIO 8L 1-face")
    for name, kw in sens:
        row = []
        for sd, extra in [(s, {}) for s in SIZES] + [(46.1, dict(A8, faces=2, fixed=fx)), (46.1, dict(A8, faces=1, fixed=fx))]:
            v = V4
            if isinstance(kw, dict): b = Board(sd, **{**extra, **kw})
            elif kw == "V": b, v = Board(sd, **extra), 16.8
            else:
                rw, dt = wires(kw)
                b = Board(sd, **{**extra, "h": h_plate(kw, sd), "rw": rw, "wire_dt": dt})
            row.append((R(b.steady(F4, v, 10)[2]), R(b.imax(F4, v, lambda i: b.steady(F4, v, i)[2]), 1)))
        res.setdefault("sensitivity", {})[name] = row
        print("%-34s" % name + "".join("  %5.1f/%4.1fA  " % r for r in row))
    print("\nwires as fins: " + "; ".join("%g m/s: R %.1f C/W, own rise %.0f K at 10 A" % ((v,) + wires(v)) for v in (0.3, 1, 3, 5, 10, 15)))
    print("plate h (one face, incl. radiation): " + "; ".join("%g m/s: %s" % (v, " / ".join("%.0f" % h_plate(v, s) for s in SIZES)) for v in (1, 3, 5, 10, 15)) + "  (46 / 40 / 36 / 32 mm)")
    # FC board of the pair: its own heat, no thick wires, top face in air, bottom face over the ESC
    print("\n== FC board of the pair, board average temperature")
    esc3v3 = pb.LOADS["esc_mcus"][1]
    share = 3.3 * esc3v3 + 1.7 * esc3v3 + (5 * esc3v3) * (1 / pb.V5_EFF - 1)
    res["FC"] = {}
    for m in ("pit", "vtx_25mW", "vtx_200mW"):
        p = pb.mode(m)["board_heat_W"] - share
        row = []
        for sd in SIZES:
            a = (sd * 1e-3) ** 2
            row.append((R(30 + p / (60 * a)), R(30 + p / (60 * a + 15 * a)), R(30 + p / (15 * 2 * a)), R(25 + p / (15 * 2 * a))))
        res["FC"][m] = {"W": p, "flight_1face / flight + h15 under / bench h15 both faces 30C amb / 25C": row}
        print("%-10s %.2f W | " % (m, p) + " | ".join("%.0f mm: flight %.0f (%.0f), bench still %.0f" % (s, r[0], r[1], r[2]) for s, r in zip(SIZES, row)))
    print("bench, VTX 200 mW, ESC idle: all-in-one 46 mm both faces h 15 + wires: %.0f C; one face: %.0f C" % (
        30 + fx / (15 * 2 * .0461 ** 2 + 1 / 12), 30 + fx / (15 * .0461 ** 2 + 1 / 12)))
    json.dump(res, open(H + "/size_thermal_result.json", "w"), indent=1)
