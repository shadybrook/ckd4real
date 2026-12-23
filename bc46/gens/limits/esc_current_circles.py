"""FAST COPY for iteration only (shapely instead of KiCad point tests); loop/check_esc_current.py stays the judge.
BC46 gate esc_current: the power copper carries the owner's ESC rating (study/STAGE5.md).

    ~/Applications/KiCad.app/.../python3 bc46/loop/check_esc_current.py [board.kicad_pcb]

Rating (owner, 12 Dec 2026, stage 3): 10 A continuous and 15 A for 4 s per motor phase on 3-4S. The battery path
carries the four ESCs together: 40 A continuous, 60 A for 4 s.

Method: IPC-2221, I = k * dT^0.44 * A^0.725 (A in mil^2; k = 0.048 outer copper, 0.024 inner). Continuous current
at a 20 C rise; the 4 s burst at a 40 C rise, as if it lasted (steady state, so conservative for 4 s). Copper:
1 oz outer, 2 oz inner (owner, stage 5 section 9); BC46_OUTER_OZ=2 reproduces the earlier all-2 oz results. A via is its plated barrel: pi * drill * 18 um (JLC average hole plating),
rated as outer copper.

Checks
1. Each FET's VBAT terminal (its pad-2 row) and GND terminal (its pad-6 row): the vias of that net in the row
   carry the phase current.
2. Each motor phase: the vias of the phase net carry it from B.Cu to the motor pad on F.Cu, and the phase pours
   on B.Cu and F.Cu together (in parallel, tied by those vias) are wide enough where the via field starts.
3. Battery entry: the VBAT vias at the shunt's VBAT pad and the GND vias at the battery GND pad carry 40 A / 60 A.
4. Planes (In4 VBAT, In1 GND, plus any other copper of the net): current spreads from the entry via field to the
   FETs. On every circle around the field's centre, from just outside the field outward, the copper crossing the
   circle on each layer (rated outer or inner) must carry the current of the FETs outside it (each FET terminal
   takes 1/3 of its ESC's 10 A / 15 A: the three phases share the ESC's battery current).
Fails on any shortfall; prints the margin of every check.
"""
import math
import os
import sys

import pcbnew
import shapely, numpy as np
from shapely.geometry import Polygon, Point
from shapely.ops import unary_union

BOARD = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(__file__), "..", "cad", "BC46.kicad_pcb")
I_CONT, I_BURST, DT_CONT, DT_BURST = 10.0, 15.0, 20.0, 40.0
N_ESC = 4
OUTER_OZ = float(os.getenv("BC46_OUTER_OZ", "1"))
# Inner copper as JLC builds it: JLC061612-1080 (6 L, 1.6 mm, 1 oz outer / 2 oz inner) lists the finished inner
# layers at 0.061 mm, not the nominal 70 um (cart.jlcpcb.com quote page, "View Stackup", 21 Dec 2026). Stricter than
# the earlier 70 um; BC46_INNER_UM=70 reproduces the earlier numbers.
T_IN_MIL = float(os.getenv("BC46_INNER_UM", "61")) / 25.4
T_OUT_MIL = 1.378 * OUTER_OZ  # 1 oz = 35 um
T_PLATE_MIL = 18e-3 / 0.0254
OX = OY = 100.0


def shp(ps):
    out = []
    for i in range(ps.OutlineCount()):
        o = ps.Outline(i); pts = [(o.CPoint(k).x / 1e6 - OX, o.CPoint(k).y / 1e6 - OY) for k in range(o.PointCount())]
        hs = []
        for h in range(ps.HoleCount(i)):
            c = ps.Hole(i, h); hs.append([(c.CPoint(k).x / 1e6 - OX, c.CPoint(k).y / 1e6 - OY) for k in range(c.PointCount())])
        if len(pts) > 2:
            out.append(Polygon(pts, hs).buffer(0))
    return unary_union(out)


def ipc_current(area_mil2, dT, inner):
    return (0.024 if inner else 0.048) * dT ** 0.44 * area_mil2 ** 0.725


def t_mil(inner):
    return T_IN_MIL if inner else T_OUT_MIL


def ipc_width_mm(I, dT, inner):
    area = (I / ((0.024 if inner else 0.048) * dT ** 0.44)) ** (1 / 0.725)
    return area / t_mil(inner) * 0.0254


def via_amps(drill_mm, dT):
    return ipc_current(math.pi * drill_mm / 0.0254 * T_PLATE_MIL, dT, inner=False)


def main():
    b = pcbnew.LoadBoard(BOARD)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones())
    T = lambda v: pcbnew.ToMM(v)
    vias = [(T(v.GetPosition().x) - OX, T(v.GetPosition().y) - OY, v.GetNetname(), T(v.GetDrillValue()))
            for v in b.GetTracks() if v.GetClass() == "PCB_VIA"]
    fps = {f.GetReference(): f for f in b.GetFootprints()}
    fails, lines = [], []

    def rect(pads, ex, ey):
        bbs = [p.GetBoundingBox() for p in pads]
        return (min(T(q.GetLeft()) for q in bbs) - OX - ex, min(T(q.GetTop()) for q in bbs) - OY - ey,
                max(T(q.GetRight()) for q in bbs) - OX + ex, max(T(q.GetBottom()) for q in bbs) - OY + ey)

    def in_rect(r, x, y):
        return r[0] <= x <= r[2] and r[1] <= y <= r[3]

    def check(name, cap_cont, cap_burst, need_cont, need_burst, detail):
        ok = cap_cont >= need_cont - 1e-9 and cap_burst >= need_burst - 1e-9
        lines.append("%s  %-34s %6.1f A / %5.1f A cont  %6.1f A / %5.1f A burst  %s"
                     % ("PASS" if ok else "FAIL", name, cap_cont, need_cont, cap_burst, need_burst, detail))
        if not ok:
            fails.append(name)

    fets = sorted(r for r, f in fps.items() if f.GetValue().startswith("SiZ340"))
    sinks = {"VBAT": [], "GND": []}
    for q in fets:
        f = fps[q]
        for net, num, ex in (("VBAT", "2", 0.6), ("GND", "6", 1.2)):
            pads = [p for p in f.Pads() if p.GetNumber() == num]
            r = rect(pads, ex, 0.4)
            vs = [v for v in vias if v[2] == net and in_rect(r, v[0], v[1])]
            check("%s %s terminal" % (q, net), sum(via_amps(v[3], DT_CONT) for v in vs),
                  sum(via_amps(v[3], DT_BURST) for v in vs), I_CONT, I_BURST, "%d vias" % len(vs))
            sinks[net].append(((r[0] + r[2]) / 2, (r[1] + r[3]) / 2))
        ph = [p for p in f.Pads() if p.GetNumber() == "9"][0].GetNetname()
        # The stitch vias are the phase net's vias between this FET's switch pad and its motor pad: on the FET's
        # board-edge side (the phase block runs to the near edge) and within its 3.1 mm block's rows (+-2 mm).
        # Bug to 20 Dec 2026: every via on the phase net counted, so a finisher's signal vias to the far back-EMF
        # divider both padded the stitch count and, by moving the mean, flipped the pour cut to the inner side
        # (esc2/fin: E1_PH_A "0.0 mm at x 39.10"). Counting fewer vias only makes the check stricter.
        _fx, _fy = T(f.GetPosition().x) - OX, T(f.GetPosition().y) - OY
        _edge_right = _fx > T(b.GetBoardEdgesBoundingBox().GetCenter().x) - OX
        vs = [v for v in vias if v[2] == ph and abs(v[1] - _fy) <= 3.55 and ((v[0] > _fx) if _edge_right else (v[0] < _fx))]
        check("%s B-F stitch" % ph, sum(via_amps(v[3], DT_CONT) for v in vs), sum(via_amps(v[3], DT_BURST) for v in vs),
              I_CONT, I_BURST, "%d vias" % len(vs))
        # phase pour width on B.Cu, cut across the row 1.0 mm out from the FET's switch pad (closer is the neck
        # next to the pad that the Board C power rule allows within 1.0 mm of a pad)
        if vs:
            fx = T(f.GetPosition().x) - OX
            pb = [p for p in f.Pads() if p.GetNumber() == "9"][0].GetBoundingBox()
            out = _edge_right
            xcut = (T(pb.GetRight()) - OX + 1.0) if out else (T(pb.GetLeft()) - OX - 1.0)
            ycs = [v[1] for v in vs]
            wl = {}
            for lyr, lname in ((pcbnew.B_Cu, "B"), (pcbnew.F_Cu, "F")):
                w = 0.0
                for z in b.Zones():
                    if z.GetNetname() == ph and z.IsOnLayer(lyr) and not z.GetIsRuleArea() and z.HasFilledPolysForLayer(lyr):
                        poly = z.GetFilledPolysList(lyr)
                        y0, y1 = min(ycs) - 2.0, max(ycs) + 2.0
                        n = int((y1 - y0) / 0.02); g = shp(poly); shapely.prepare(g)
                        ys = y0 + 0.02 * np.arange(n); w += 0.02 * int(shapely.contains_xy(g, np.full(n, xcut), ys).sum())
                wl[lname] = w
            cap = lambda dT: sum(ipc_current(w / 0.0254 * T_OUT_MIL, dT, False) for w in wl.values())
            check("%s phase pour F+B" % ph, cap(DT_CONT), cap(DT_BURST), I_CONT, I_BURST,
                  "B %.2f + F %.2f mm at x %.2f" % (wl["B"], wl["F"], xcut))
    # battery entry
    r1 = fps["R1"]
    r1v = [p for p in r1.Pads() if p.GetNetname() == "VBAT"]
    p2 = [p for f in fps.values() for p in f.Pads() if f.GetValue() == "GND" and f.GetReference().startswith("P")
          and p.GetNetname() == "GND" and T(p.GetSize().x) > 2.0]   # T(): KiCad sizes are nm (bug to 16 Dec 2026: every GND pad counted)
    entry, entry_vias = {}, {}
    for net, pads, ex in (("VBAT", r1v, 2.5), ("GND", p2, 1.0)):
        r = rect(pads, ex, ex)
        vs = [v for v in vias if v[2] == net and in_rect(r, v[0], v[1])]
        entry_vias[net] = vs
        check("battery %s entry vias" % net, sum(via_amps(v[3], DT_CONT) for v in vs), sum(via_amps(v[3], DT_BURST) for v in vs),
              N_ESC * I_CONT, N_ESC * I_BURST, "%d vias" % len(vs))
        entry[net] = (sum(v[0] for v in vs) / max(1, len(vs)), sum(v[1] for v in vs) / max(1, len(vs)))
    # plane spreading: every copper layer of the net counts, each at its own IPC rating (outer / inner)
    for net, lname in (("VBAT", "In4.Cu"), ("GND", "In1.Cu")):
        layers = []
        for z in b.Zones():
            if z.GetNetname() != net or z.GetIsRuleArea():
                continue
            for ly in z.GetLayerSet().Seq():
                if z.HasFilledPolysForLayer(ly):
                    layers.append((b.GetLayerName(ly), ly in (pcbnew.F_Cu, pcbnew.B_Cu), shp(z.GetFilledPolysList(ly))))
        cx, cy = entry[net]
        r0 = max(math.hypot(v[0] - cx, v[1] - cy) for v in entry_vias[net]) + 0.5
        worst = None
        # gens/limits: also print every circle from 2.0 mm, inside the gate's first circle r0, with the share of entry vias inside it
        dist = sorted(math.hypot(v[0] - cx, v[1] - cy) for v in entry_vias[net])
        print("%s entry field: %d vias, distances from its centre: median %.2f, last six %s; gate starts at r0 = %.2f mm" % (net, len(dist), dist[len(dist) // 2], ["%.2f" % d for d in dist[-6:]], r0))
        for r in [2.0 + 0.25 * k for k in range(24)]:
            n = int(2 * math.pi * r / 0.02); aa = 2 * math.pi * np.arange(n) / n; xs, ys = cx + r * np.cos(aa), cy + r * np.sin(aa); cc = cb = 0
            for name, outer, pp in layers:
                w = 2 * math.pi * r / n * int(shapely.contains_xy(pp, xs, ys).sum())
                cc += ipc_current(w / 0.0254 * t_mil(not outer), DT_CONT, not outer); cb += ipc_current(w / 0.0254 * t_mil(not outer), DT_BURST, not outer)
            ins = sum(d <= r for d in dist) / len(dist)
            print("   r %.2f: copper carries %5.1f / %5.1f A; vias inside %3.0f %% -> needs %4.1f / %4.1f A; full need 40 / 60 %s" % (r, cc, cb, 100 * ins, 40 * ins, 60 * ins, "" if cc >= 40 * ins and cb >= 60 * ins else "SHORT"))
        for r in [r0 + 0.5 * k for k in range(60)]:
            out = [s for s in sinks[net] if math.hypot(s[0] - cx, s[1] - cy) > r]
            if not out:
                break
            Ic = len(out) * I_CONT / 3.0
            Ib = len(out) * I_BURST / 3.0
            n = max(64, int(2 * math.pi * r / 0.05))
            cu = {}
            aa = 2 * math.pi * np.arange(n) / n; xs, ys = cx + r * np.cos(aa), cy + r * np.sin(aa)
            for name, outer, pp in layers:
                shapely.prepare(pp); h = int(shapely.contains_xy(pp, xs, ys).sum())
                if h:
                    cu[(name, outer)] = cu.get((name, outer), 0.0) + 2 * math.pi * r / n * h
            cap_c = sum(ipc_current(w / 0.0254 * t_mil(not o), DT_CONT, not o) for (nm, o), w in cu.items())
            cap_b = sum(ipc_current(w / 0.0254 * t_mil(not o), DT_BURST, not o) for (nm, o), w in cu.items())
            m = min(cap_c / Ic, cap_b / Ib)
            if worst is None or m < worst[0]:
                worst = (m, r, cu, cap_c, cap_b, Ic, Ib)
        m, r, cu, cap_c, cap_b, Ic, Ib = worst
        ok = m >= 1.0
        lines.append("%s  %-34s %6.1f A / %5.1f A cont  %6.1f A / %5.1f A burst  worst circle r %.1f mm: %s"
                     % ("PASS" if ok else "FAIL", "%s planes spreading" % net, cap_c, Ic, cap_b, Ib, r,
                        ", ".join("%s %.1f mm" % (nm, w) for (nm, o), w in sorted(cu.items()))))
        if not ok:
            fails.append("%s plane" % net)
    print("\n".join(lines))
    print("esc_current: %d checks, %s" % (len(lines), "PASS" if not fails else "FAIL (%d): %s" % (len(fails), " ".join(fails[:20]))))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
