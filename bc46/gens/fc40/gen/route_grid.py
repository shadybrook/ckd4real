"""Grid router for the generated boards: an alternative to Freerouting, run in plain Python + numpy.

    python3 route_grid.py OUT_DIR [--seed-order N] [--max-expand N]

Reads OUT_DIR/route_in.json (pcb_build.py extract) and writes OUT_DIR/route_out.json (tracks and vias for
pcb_build.py apply). KiCad's DRC stays the judge; this router only aims to hand it a clean board.

How it works
- 0.05 mm grid over the board. Signal layers are the copper layers that are not planes (route_in.json
  plane_nets): F.Cu, In2.Cu, B.Cu on 4 layers; F.Cu, In2.Cu, In3.Cu, B.Cu on 6. A via reaches every plane.
- Clearance by "halos": every copper item marks the grid points closer than (half track width + 0.15 mm
  clearance + margin) for each width class. A point is blocked for net n when some other net's item marks it.
  Each halo keeps count, sum and sum of squares of the marking net ids, so items can be removed again
  (rip-up) and "all marks are net n" is exact (zero variance).
- Width classes as the board's net classes: signals 0.15 mm, Rail (VDD) 0.3 mm, Power 0.5 mm, outer layers
  only for Rail and Power. Power may drop to 0.3 mm (the requirement floor) at a cost, and Power/Rail may neck
  to 0.15 mm only within 0.9 mm of their own pad, in pieces under 1 mm (requirements.json power_nets rule).
- A* with 45-degree moves, via cost, a small penalty for hugging other copper. Multi-pin nets grow a tree:
  each step routes the nearest unconnected island to the tree. GND islands route to the nearest legal via.
- Rip-up and reroute: when a connection fails, a soft search that may cross other routed nets finds which
  nets are in the way; those are ripped up and queued again.
- Vias never sit in an SMD pad, never in a rule area that forbids them, and keep 0.25 mm hole-to-hole.
"""
import heapq
import json
import math
import os
import sys
import time
from collections import deque

import numpy as np

G = 0.05                       # grid pitch, mm
CLR = 0.15                     # copper clearance on inner layers, and the via rule (vias span every layer)
CLR_OUT = 0.15                 # outer-layer clearance; set from route_in.json "outer_rules" in main()
RAIL_AS_SIGNAL = False         # rails take the signal rules (outer_rules rail_as_signal, BC46 section 14)
CLR_BIG = None                 # outer clearance the Power and Rail net classes keep (KiCad uses the larger class
                               # clearance of the two items); None = CLR_OUT. From "outer_rules" "class_clearance".
EDGE = 0.30                    # copper to board edge
HOLE_CLR = 0.25                # hole to other copper
H2H = 0.25                     # hole to hole
M = 0.012                      # margin for grid sampling (diagonal steps lose < 0.004 mm)
SIG = ["F.Cu", "In2.Cu", "B.Cu"]   # set from route_in.json in main()
HIST_STEP = int(os.environ.get("ROUTE_HIST", "4"))   # 0 turns the congestion history off
HIST_R, HIST_MAX = 3, 80                             # grid cells around a contested path cell; cost ceiling
PLANES = ["In1.Cu"]
OUTER = ["F.Cu", "B.Cu"]
WID = {1: 0.15, 2: 0.30, 3: 0.50, 4: 0.60, 5: 1.00}   # 0.6: Board C inner floor; 1.0: power inside on 6 layers
WID1_OUT = 0.15               # signal width on outer layers (level 1); 0.10 with 1 oz outer copper


def wid(L, k):
    return WID1_OUT if (k == 1 and L in OUTER) else WID[k]


def clr(L):
    return CLR_OUT if L in OUTER else CLR
VIAS = {"s": (0.45, 0.25), "p": (0.60, 0.30)}
MID_NETS = {"V5", "LDO_IN", "VBUS"}   # 1 A class on 6 layers (study/STAGE5.md section 14)
NECK_R = 0.9
NECK_PIECE = 0.85


def seg_dist(X, Y, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return np.hypot(X - x1, Y - y1)
    t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
    return np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))


def poly_dist(X, Y, outlines):
    """Distance to a polygon's copper: 0 inside, else distance to the nearest edge."""
    d = np.full(X.shape, np.inf)
    inside = np.zeros(X.shape, bool)
    for pts in outlines:
        n = len(pts)
        for k in range(n):
            x1, y1 = pts[k]
            x2, y2 = pts[(k + 1) % n]
            d = np.minimum(d, seg_dist(X, Y, x1, y1, x2, y2))
            cross = ((y1 > Y) != (y2 > Y)) & (X < (x2 - x1) * (Y - y1) / ((y2 - y1) or 1e-12) + x1)
            inside ^= cross
    d[inside] = 0.0
    return d


class Item:
    __slots__ = ("id", "net", "kind", "layers", "geo", "fixed", "bbox", "pad", "drill", "soft")

    def __init__(self, iid, net, kind, layers, geo, fixed, pad=None, drill=0.0):
        self.id, self.net, self.kind, self.layers, self.geo, self.fixed, self.pad, self.drill = \
            iid, net, kind, layers, geo, fixed, pad, drill
        self.soft = False
        if kind == "poly":
            xs = [p[0] for o in geo for p in o]
            ys = [p[1] for o in geo for p in o]
            self.bbox = (min(xs), min(ys), max(xs), max(ys))
        elif kind == "seg":
            x1, y1, x2, y2, w = geo
            self.bbox = (min(x1, x2) - w / 2, min(y1, y2) - w / 2, max(x1, x2) + w / 2, max(y1, y2) + w / 2)
        else:
            x, y, r = geo
            self.bbox = (x - r, y - r, x + r, y + r)

    def dist(self, X, Y):
        if self.kind == "poly":
            return poly_dist(X, Y, self.geo)
        if self.kind == "seg":
            x1, y1, x2, y2, w = self.geo
            return seg_dist(X, Y, x1, y1, x2, y2) - w / 2
        x, y, r = self.geo
        return np.hypot(X - x, Y - y) - r


class Halo:
    """Count, sum and sum of squares of net ids of items within radius R of each grid point."""

    def __init__(self, N, R):
        self.R = R
        self.c = np.zeros((N, N), np.int32)           # int32 throughout: net ids < 2000, a few marks per point
        self.s = np.zeros((N, N), np.int32)
        self.q = np.zeros((N, N), np.int32)

    def add(self, sl, mask, net, sign):
        m = mask.astype(np.int32) * sign
        self.c[sl] += m
        self.s[sl] += m * net
        self.q[sl] += m * (net * net)

    def blocked(self, n):
        c = self.c
        return (c > 0) & ~((self.s == c * n) & (self.q == c * (n * n)))


class Router:
    def __init__(self, data, max_expand, rip=()):
        self.d = data
        self.rip = set(rip)            # repair mode: these nets' tracks/vias are dropped and routed again
        self.max_expand = max_expand
        W, H = data["board"]["size"]
        self.W, self.H = W, H
        self.N = N = int(round(max(W, H) / G)) + 1
        self.N2 = N * N
        ax = np.arange(N) * G
        self.X, self.Y = np.meshgrid(ax, ax)               # [j, i] = (y, x)
        rc = data["board"].get("corner_r", 0.0)
        X, Y = self.X, self.Y
        e = np.minimum(np.minimum(X, W - X), np.minimum(Y, H - Y))
        for cx, cy in ((rc, rc), (W - rc, rc), (rc, H - rc), (W - rc, H - rc)):
            corner = (np.abs(X - cx) <= rc) & (np.abs(Y - cy) <= rc) & ((X - cx) * (cx - W / 2) > 0) & ((Y - cy) * (cy - H / 2) > 0)
            e = np.where(corner, np.minimum(e, rc - np.hypot(X - cx, Y - cy)), e)
        e[(X > W) | (Y > H)] = -1
        self.edge = e
        nets = sorted({p["net"] for p in data["pads"] if p["net"]} | {t["net"] for t in data["tracks"]} | {v["net"] for v in data["vias"]})
        self.nid = {n: i + 1 for i, n in enumerate(nets)}
        self.nname = {i: n for n, i in self.nid.items()}
        self.OBST = len(nets) + 1
        self.power = set(data["power_nets"])
        self.rail = set(data["rail_nets"])
        self.plane = {n: l for l, n in data["plane_nets"].items()}
        big = self.power if RAIL_AS_SIGNAL else self.power | self.rail
        self.big = {self.nid[n] for n in big if n in self.nid}
        self.big_ex = max(0.0, (CLR_BIG or CLR_OUT) - CLR_OUT)   # Power/Rail copper claims this much more outside
        # halos: per signal layer per width level; vias (all layers together) per via size; fixed-only copies
        self.h = {L: {k: Halo(N, wid(L, k) / 2 + clr(L) + M) for k in WID} for L in SIG}
        # Power/Rail nets keep the class clearance on the outer layers from every other net's copper, not only the
        # other way round (Generation 7: the finisher's power tracks came 0.11-0.14 mm from signal pads)
        self.hb = ({L: {k: Halo(N, wid(L, k) / 2 + clr(L) + M + self.big_ex) for k in WID} for L in OUTER if L in SIG}
                   if self.big_ex else {})
        self.hv = {s: Halo(N, VIAS[s][0] / 2 + CLR + M) for s in VIAS}
        self.fh = {L: Halo(N, wid(L, 1) / 2 + clr(L) + M) for L in SIG}
        self.fhv = Halo(N, VIAS["s"][0] / 2 + CLR + M)
        self.drill = np.zeros((N, N), np.int32)            # points too close to an existing hole for a new via
        self.drill_fixed = np.zeros((N, N), np.int32)
        self.items = {}
        self.next_id = 0
        self.routed = {}                                   # net -> [item ids]
        self.gate_nets = set(data.get("gate_nets", []))
        self.gate_near = np.zeros((N, N), bool)
        for p in data["pads"]:
            gx, gy = p["gate_xy"]
            sl = self.window((gx, gy, gx, gy), 1.0)
            self.gate_near[sl] |= np.hypot(self.X[sl] - gx, self.Y[sl] - gy) < 0.95
        self.static_masks()
        self.load_fixed()

    # ------------------------------------------------------------------ geometry bookkeeping
    def window(self, bbox, R):
        N = self.N
        i0 = max(0, int(math.floor((bbox[0] - R) / G)))
        i1 = min(N, int(math.ceil((bbox[2] + R) / G)) + 1)
        j0 = max(0, int(math.floor((bbox[1] - R) / G)))
        j1 = min(N, int(math.ceil((bbox[3] + R) / G)) + 1)
        return (slice(j0, j1), slice(i0, i1))

    def new_item(self, net, kind, layers, geo, fixed, pad=None, drill=0.0, soft=False):
        it = Item(self.next_id, net, kind, layers, geo, fixed, pad, drill)
        it.soft = soft
        self.items[it.id] = it
        self.next_id += 1
        self.stamp(it, +1)
        if not fixed:
            self.routed.setdefault(net, []).append(it.id)
        return it

    def stamp(self, it, sign):
        Rmax = max(VIAS["p"][0] / 2, WID[5] / 2) + CLR + M + 0.05
        sl = self.window(it.bbox, Rmax)
        X, Y = self.X[sl], self.Y[sl]
        d = it.dist(X, Y)
        nid = it.net
        # a via's hole must keep HOLE_CLR from other copper: where the outer clearance is thinner than that
        # needs, mark the via as wider on the outer layers (its own copper is unchanged)
        ex = max(0.0, it.drill + HOLE_CLR - (it.geo[2] + CLR_OUT)) if (it.kind == "circ" and it.drill and not it.pad) else 0.0
        for L in it.layers:
            if L in self.h:
                dL = d - ex if (ex and L in OUTER) else d
                if L in OUTER and self.big_ex and nid in self.big:
                    dL = dL - self.big_ex
                for k, h in self.h[L].items():
                    h.add(sl, dL < h.R, nid, sign)
                for k, h in self.hb.get(L, {}).items():
                    h.add(sl, d - ex < h.R if (ex and L in OUTER) else d < h.R, nid, sign)
                if it.fixed:
                    self.fh[L].add(sl, dL < self.fh[L].R, nid, sign)
        if any(L in self.h for L in it.layers) and not getattr(it, "soft", False):   # rail islands let vias through
            for h in self.hv.values():
                h.add(sl, d < h.R, nid, sign)
            if it.fixed:
                self.fhv.add(sl, d < self.fhv.R, nid, sign)
        if it.drill:
            x, y = (it.pad["x"], it.pad["y"]) if it.pad else (it.geo[0], it.geo[1])
            m = (np.hypot(X - x, Y - y) < it.drill + H2H + VIAS["p"][1] / 2 + M).astype(np.int32) * sign
            self.drill[sl] += m
            if it.fixed:
                self.drill_fixed[sl] += m

    def remove_net(self, net):
        for iid in self.routed.pop(net, []):
            self.stamp(self.items.pop(iid), -1)

    def static_masks(self):
        N = self.N
        self.tko = {L: {k: np.zeros((N, N), bool) for k in WID} for L in SIG}
        # negotiated congestion (PathFinder-style history, STAGE5 section 13): cells where nets fought get dearer
        # for everyone, so later routes spread out instead of ripping the same neighbours over and over
        self.hist = {L: np.zeros((N, N), np.int16) for L in SIG}
        self.vko = {s: np.zeros((N, N), bool) for s in VIAS}
        for a in self.d["areas"]:
            it = Item(-1, 0, "poly", a["layers"], a["poly"], True)
            sl = self.window(it.bbox, 0.6)
            dd = it.dist(self.X[sl], self.Y[sl])
            if a["no_tracks"]:
                for L in a["layers"]:
                    if L in self.tko:
                        for k in WID:
                            self.tko[L][k][sl] |= dd < wid(L, k) / 2 + M
            if a["no_vias"]:
                for s in VIAS:
                    self.vko[s][sl] |= dd < VIAS[s][0] / 2 + M
        for p in self.d["pads"]:                           # no via in (or touching) an SMD pad
            for L in ("F.Cu", "B.Cu"):
                if L in p["layers"] and not p["drill"]:
                    it = Item(-1, 0, "poly", [L], p["layers"][L], True)
                    sl = self.window(it.bbox, 0.6)
                    dd = it.dist(self.X[sl], self.Y[sl])
                    for s in VIAS:
                        self.vko[s][sl] |= dd < VIAS[s][0] / 2 + 0.05

    def load_fixed(self):
        d = self.d
        self.pad_items = []
        for p in d["pads"]:
            net = self.nid.get(p["net"], self.OBST) if p["net"] else self.OBST
            if p["npth"]:
                self.new_item(self.OBST, "circ", SIG + PLANES, (p["x"], p["y"], p["drill"] + HOLE_CLR - min(CLR, CLR_OUT)), True, drill=p["drill"])
                continue
            for L, outl in p["layers"].items():
                it = self.new_item(net, "poly", [L], outl, True, pad=p, drill=p["drill"] if L == "F.Cu" else 0.0)
                self.pad_items.append(it)
        sp = d.get("soft_pours") or {}
        for z in d.get("pours", []):                   # power pours: fixed copper of their net
            if z["layer"] in SIG and z["net"] in self.nid:
                soft = z["layer"] == sp.get("layer") and z["net"] in sp.get("nets", [])
                for k, outl in enumerate(z["poly"]):
                    it = self.new_item(self.nid[z["net"]], "poly", [z["layer"]], [outl], True, soft=soft)
        for h in d["board"].get("holes", []):
            pass                                           # mounting holes are NPTH pads of the H footprints
        # Placement fan-out is fixed. In repair mode the existing routing is kept but may be ripped up like our
        # own (it is "routed", not fixed), except the nets in self.rip, which start from their pads.
        repair = bool(self.rip)
        for t in d["tracks"]:
            if t["net"] in self.rip:
                continue
            self.new_item(self.nid[t["net"]], "seg", [t["layer"]], (t["x1"], t["y1"], t["x2"], t["y2"], t["w"]), not repair)
        for v in d["vias"]:
            if v["net"] in self.rip:
                continue
            self.new_item(self.nid[v["net"]], "circ", SIG + PLANES, (v["x"], v["y"], v["d"] / 2), not repair, drill=v["drill"] / 2)

    # ------------------------------------------------------------------ islands of a net
    def islands(self, net):
        """Union-find over the net's items (pads, tracks, vias, routed or fixed); returns lists of item ids.
        For a plane net, items touching the plane layer join the island 'P' (index 0 when present)."""
        ids = [i for i, it in self.items.items() if it.net == net]
        par = {i: i for i in ids}
        par["P"] = "P"

        def f(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def u(a, b):
            par[f(a)] = f(b)

        def touch(a, b):
            if a.bbox[0] > b.bbox[2] + 0.01 or b.bbox[0] > a.bbox[2] + 0.01 or a.bbox[1] > b.bbox[3] + 0.01 or b.bbox[1] > a.bbox[3] + 0.01:
                return False
            common = set(a.layers) & set(b.layers)
            if not common:
                return False
            for s, o in ((a, b), (b, a)):              # an anchor point of one inside the other's copper
                for x, y in anchors(s):
                    if o.dist(np.array([x]), np.array([y]))[0] <= 0.002:
                        return True
            return False

        def anchors(it):
            if it.kind == "seg":
                return [(it.geo[0], it.geo[1]), (it.geo[2], it.geo[3])]
            if it.kind == "circ":
                return [(it.geo[0], it.geo[1])]
            if it.kind == "poly" and it.pad is None:          # a pour: its outline points (pads lie inside it)
                return [p for o in it.geo for p in o[::max(1, len(o) // 64)]]
            if it.kind == "poly":                              # a pad: its corners and centre
                return [p for o in it.geo for p in o] + [(it.pad["x"], it.pad["y"])]
            return []

        its = [self.items[i] for i in ids]
        bypad = {}
        for it in its:
            if it.pad is not None:
                key = (it.pad["ref"], it.pad["num"], it.pad["x"], it.pad["y"])
                if key in bypad:
                    u(it.id, bypad[key])
                bypad[key] = it.id
        for k, a in enumerate(its):
            for b in its[k + 1:]:
                if touch(a, b):
                    u(a.id, b.id)
        pl = self.plane.get(self.nname.get(net))
        if pl:
            for it in its:
                if pl in it.layers:
                    u(it.id, "P")
        groups = {}
        for i in ids:
            groups.setdefault(f(i), []).append(i)
        out = list(groups.values())
        if pl:                                          # islands still off the plane
            return [g for g in out if f(g[0]) != f("P")], True
        return out, False

    # ------------------------------------------------------------------ per-connection cost maps
    def net_class(self, name):
        """nom: width level aimed for per layer; floor: least level allowed away from a pad (below it only as a
        neck-down within NECK_R of the net's own pad, outer layers only). Checked nets (requirements.json
        power_nets_min_width_mm) also need the neck inside the gate's own pad estimate."""
        gate = name in self.gate_nets
        six = len(SIG) > 3                # 6 layers, 2 oz inner (BC46, study/STAGE5.md): power and rails may go inside
        if six and name in MID_NETS:      # BC46 section 14: V5 0.93 A worst; IPC-2221 0.3 mm 1 oz outer 1.0 A,
            lv = {L: (2 if L in OUTER else 4) for L in SIG}   # 0.6 mm 2 oz inner 1.36 A (10 C rise); Board C's rule
            return dict(nom=dict(lv), floor=dict(lv), layers=SIG, via="s", via_cost=200, gate=gate)
        if six and name[:1] == "E" and "_PH_" in name:   # phase: motor current runs in the pours (section 4);
            return dict(nom={L: 1 for L in SIG}, floor={L: 1 for L in SIG}, layers=SIG, via="s", via_cost=160,
                        gate=gate)     # routed links reach the driver PH pin, bootstrap cap and BEMF divider only
        if six and name in self.rail:    # rails carry 0.06-0.10 A each (model/power_budget_result.json): signal width
            return dict(nom={L: 1 for L in SIG}, floor={L: 1 for L in SIG}, layers=SIG, via="s", via_cost=160, gate=gate)
        if name in self.power:
            if six:                        # 0.5 mm outside; 1.0 mm inside (IPC-2221 inner 2 oz: 2.7 A)
                lv = {L: (3 if L in OUTER else 5) for L in SIG}
                return dict(nom=dict(lv), floor={L: (2 if L in OUTER else 5) for L in SIG}, layers=SIG, via="p", via_cost=400, gate=gate)
            return dict(nom={L: 3 for L in OUTER}, floor={L: 2 for L in OUTER}, layers=OUTER, via="p", via_cost=400, gate=gate)
        if name in self.rail:          # rails: 0.3 mm outer, 0.6 mm on inner layers (inner rule 0.6)
            lv = {L: (2 if L in OUTER or six else 4) for L in SIG}   # 6 layers: 0.3 mm inside too (1.1 A)
            return dict(nom=dict(lv), floor=dict(lv),
                        layers=SIG, via="p", via_cost=200, gate=gate)
        return dict(nom={L: 1 for L in SIG}, floor={L: 1 for L in SIG}, layers=SIG, via="s", via_cost=160, gate=False)

    def maps(self, net, cls, soft=False):
        name = self.nname[net]
        layers = cls["layers"]
        neck = np.zeros((self.N, self.N), bool)
        if max(cls["nom"].values()) > 1:
            for it in self.pad_items:
                if it.net == net:
                    p = it.pad
                    sl = self.window((p["x"], p["y"], p["x"], p["y"]), NECK_R)
                    gx, gy = p["gate_xy"]
                    near = np.hypot(self.X[sl] - p["x"], self.Y[sl] - p["y"]) < NECK_R
                    if cls["gate"]:
                        near &= self.gate_near[sl]
                    neck[sl] |= near
        costs, lvls = [], {}
        for L in layers:
            free = {}
            for k in WID:
                hh = self.hb[L][k] if (net in self.big and L in self.hb) else self.h[L][k]
                free[k] = ~hh.blocked(net) & (self.edge >= EDGE + wid(L, k) / 2 + M) & ~self.tko[L][k]
            lvl = np.where(free[5], 5, np.where(free[4], 4, np.where(free[3], 3, np.where(free[2], 2, np.where(free[1], 1, 0))))).astype(np.uint8)
            lvls[L] = lvl
            nom, floor = cls["nom"][L], cls["floor"][L]
            nk = neck if L in OUTER else np.zeros_like(neck)
            if nom == 1:
                c = np.where(lvl >= 2, 10, np.where(lvl == 1, 14, 0)) + np.where(lvl > 0, 3 if L not in OUTER else 0, 0)
            else:
                c = np.where(lvl >= nom, 8 if L not in OUTER else 10,
                             np.where(lvl >= floor, 22, np.where((lvl >= 1) & nk, 35, 0)))
            if HIST_STEP:
                c = np.where(c > 0, np.minimum(c.astype(np.int16) + self.hist[L], 240), 0)
            if soft:
                fixed_ok = ~self.fh[L].blocked(net) & (self.edge >= EDGE + wid(L, 1) / 2 + M) & ~self.tko[L][1]
                c = np.where((c == 0) & fixed_ok, 250, c)
            costs.append(c.astype(np.uint8).tobytes())
        s = cls["via"]
        vr = VIAS[s][0] / 2
        via = ~self.hv[s].blocked(net) & (self.edge >= EDGE + vr + M) & ~self.vko[s] & (self.drill == 0)
        vcost = np.where(via, cls["via_cost"], 0)
        if soft:
            vfix = ~self.fhv.blocked(net) & (self.edge >= EDGE + vr + M) & ~self.vko[s] & (self.drill_fixed == 0)
            vcost = np.where((vcost == 0) & vfix, cls["via_cost"] + 1500, vcost)
        return b"".join(costs), [int(v) for v in vcost.ravel()], lvls, neck

    def item_cells(self, it, layers):
        """Grid points inside an item's copper, per allowed layer (flat state indices)."""
        out = []
        sl = self.window(it.bbox, 0.0)
        X, Y = self.X[sl], self.Y[sl]
        d = it.dist(X, Y)
        if it.kind == "seg":
            inside = d <= -it.geo[4] / 2 + 0.03               # on the centreline: clean T-junctions
        else:
            inside = d <= -0.0
        jj, ii = np.nonzero(inside)
        jj = jj + sl[0].start
        ii = ii + sl[1].start
        for li, L in enumerate(layers):
            if L in it.layers:
                out.extend((li * self.N2 + jj * self.N + ii).tolist())
        return out

    # ------------------------------------------------------------------ search
    def astar(self, cost, vcost, nl, starts, goals, plane_goal, anchors):
        N, N2 = self.N, self.N2
        if not anchors:
            anchors = [(0, 0)]
        ax = [a[0] for a in anchors]
        ay = [a[1] for a in anchors]
        na = len(anchors)

        def hf(x, y):
            best = 1e18
            for k in range(na):
                dx = abs(x - ax[k])
                dy = abs(y - ay[k])
                v = (dx + dy) * 10 - (min(dx, dy) * 5.86)
                if v < best:
                    best = v
            return best * 1.25

        g = {}
        par = {}
        heap = []
        for s in starts:
            if cost[s]:
                g[s] = 0.0
                par[s] = -1
                r = s % N2
                heap.append((0 if plane_goal else hf(r % N, r // N), 0.0, s))
        heapq.heapify(heap)
        dirs = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0), (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142))
        expanded = 0
        while heap:
            f, gs, s = heapq.heappop(heap)
            if gs > g.get(s, 1e18):
                continue
            r = s % N2
            if s in goals:
                return self._path(par, s), False
            if plane_goal and vcost[r] and par[s] != -1:
                return self._path(par, s), True
            expanded += 1
            if expanded > self.max_expand:
                return None, False
            y, x = divmod(r, N)
            for dx, dy, m in dirs:
                nx, ny = x + dx, y + dy
                if 0 <= nx < N and 0 <= ny < N:
                    t = s + dy * N + dx
                    c = cost[t]
                    if c:
                        ng = gs + c * m
                        if ng < g.get(t, 1e18):
                            g[t] = ng
                            par[t] = s
                            heapq.heappush(heap, (ng + (0 if plane_goal else hf(nx, ny)), ng, t))
            vc = vcost[r]
            if vc and nl > 1:
                L = s // N2
                for L2 in range(nl):
                    if L2 != L:
                        t = L2 * N2 + r
                        if cost[t]:
                            ng = gs + vc
                            if ng < g.get(t, 1e18):
                                g[t] = ng
                                par[t] = s
                                heapq.heappush(heap, (ng + (0 if plane_goal else hf(x, y)), ng, t))
        return None, False

    @staticmethod
    def _path(par, s):
        out = []
        while s != -1:
            out.append(s)
            s = par[s]
        return out[::-1]

    # ------------------------------------------------------------------ path -> copper
    def emit(self, net, cls, path, end_via, layers, lvls, neck):
        N, N2 = self.N, self.N2
        made = []
        runs = []
        cur = []
        prevL = None
        vias = []
        for s in path:
            L, r = divmod(s, N2)
            y, x = divmod(r, N)
            if prevL is not None and L != prevL:
                runs.append((prevL, cur))
                cur = [cur[-1]]
                vias.append(cur[0])
            cur.append((x, y)) if not cur or cur[-1] != (x, y) else None
            prevL = L
        runs.append((prevL, cur))
        if end_via:
            vias.append(runs[-1][1][-1])
        vd, vdr = VIAS[cls["via"]]
        for (x, y) in vias:
            made.append(self.new_item(net, "circ", SIG + PLANES, (x * G, y * G, vd / 2), False, drill=vdr / 2))
        for li, cells in runs:
            L = layers[li]
            if len(cells) < 2:
                continue
            lvl = lvls[L]
            nomL, floorL = cls["nom"][L], cls["floor"][L]

            def level(x, y):
                return min(int(lvl[y, x]), nomL)

            def ok_line(a, b, lev):
                (x1, y1), (x2, y2) = a, b
                n = max(abs(x2 - x1), abs(y2 - y1))
                sx = (x2 - x1) // n if n else 0
                sy = (y2 - y1) // n if n else 0
                for k in range(n + 1):
                    x, y = x1 + sx * k, y1 + sy * k
                    if lvl[y, x] < lev or (lev < floorL and not neck[y, x]):
                        return False
                return True

            levs = [level(x, y) for x, y in cells]
            corners = [0] + [k for k in range(1, len(cells) - 1)
                             if (cells[k][0] - cells[k - 1][0], cells[k][1] - cells[k - 1][1]) !=
                             (cells[k + 1][0] - cells[k][0], cells[k + 1][1] - cells[k][1]) or levs[k] != levs[k + 1]] + [len(cells) - 1]
            i = 0
            segs = []
            while i < len(cells) - 1:
                best = None
                for j in reversed([c for c in corners if c > i]):
                    a, b = cells[i], cells[j]
                    dx, dy = b[0] - a[0], b[1] - a[1]
                    lev = min(levs[i:j + 1])
                    if dx == 0 or dy == 0 or abs(dx) == abs(dy):
                        if ok_line(a, b, lev):
                            best = (j, [(a, b, lev)])
                            break
                        continue
                    m = min(abs(dx), abs(dy))
                    sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
                    for knee in ((a[0] + sx * m, a[1] + sy * m), (b[0] - sx * m, b[1] - sy * m)):
                        if ok_line(a, knee, lev) and ok_line(knee, b, lev):
                            best = (j, [(a, knee, lev), (knee, b, lev)])
                            break
                    if best:
                        break
                if best is None:                       # fall back to the next grid step
                    best = (i + 1, [(cells[i], cells[i + 1], min(levs[i], levs[i + 1]))])
                segs.extend(best[1])
                i = best[0]
            for (x1, y1), (x2, y2), lev in segs:
                w = wid(L, lev)
                pieces = 1
                length = math.hypot(x2 - x1, y2 - y1) * G
                if lev < floorL:
                    pieces = max(1, int(math.ceil(length / NECK_PIECE)))
                n = max(abs(x2 - x1), abs(y2 - y1))
                for p in range(pieces):
                    a = round(n * p / pieces)
                    b = round(n * (p + 1) / pieces)
                    sx = (x2 - x1) / n if n else 0
                    sy = (y2 - y1) / n if n else 0
                    made.append(self.new_item(net, "seg", [L], ((x1 + sx * a) * G, (y1 + sy * a) * G,
                                                                 (x1 + sx * b) * G, (y1 + sy * b) * G, w), False))
        return made

    # ------------------------------------------------------------------ nets
    def connect_once(self, net, cls, soft=False, dead=frozenset()):
        """Route one island to the rest. Returns 'done', 'routed', or ('fail', soft path or None). Islands holding
        an item in `dead` (found unreachable earlier) are not tried again; 'done' if only those are left."""
        groups, plane = self.islands(net)
        if plane:
            todo = [g for g in groups if not (set(g) & dead)]
            if not todo:
                return "done"
        elif len(groups) <= 1 or all(set(g) & dead for g in groups if g is not max(groups, key=len)):
            return "done"
        layers = cls["layers"]
        cost, vcost, lvls, neck = self.maps(net, cls, soft)
        def pts(g):
            out = []
            for i in g:
                it = self.items[i]
                if it.pad:
                    out.append((it.pad["x"], it.pad["y"]))
                elif it.kind == "poly":                # a pour: a sample of its outline
                    o = it.geo[0]
                    out.extend(o[::max(1, len(o) // 16)])
                else:
                    out.append((it.geo[0], it.geo[1]))
            return out
        if plane:
            src = min(todo, key=len)
            goals, anchors = set(), []
        else:
            tree = max(groups, key=len)
            rest = [g for g in groups if g is not tree and not (set(g) & dead)]
            tp = pts(tree)
            src = min(rest, key=lambda g: min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in pts(g) for b in tp))
            goals = set()
            for i in tree:
                goals.update(self.item_cells(self.items[i], layers))
            sp = pts(src)
            near = sorted(tp, key=lambda b: min(math.hypot(a[0] - b[0], a[1] - b[1]) for a in sp))[:6]
            anchors = [(round(x / G), round(y / G)) for x, y in near]
        self.last_src = src
        starts = []
        for i in src:
            starts.extend(self.item_cells(self.items[i], layers))
        path, end_via = self.astar(cost, vcost, len(layers), starts, goals, plane, anchors)
        if path is None:
            return ("fail", None)
        if soft:
            return ("fail", path)
        self.emit(net, cls, path, end_via, layers, lvls, neck)
        return "routed"

    def victims(self, net, cls, path):
        N, N2 = self.N, self.N2
        layers = cls["layers"]
        R = max(WID[max(cls["nom"].values())] / 2, VIAS[cls["via"]][0] / 2) + CLR + M + 0.02
        hit = set()
        pts = []
        for s in path:
            L, r = divmod(s, N2)
            y, x = divmod(r, N)
            pts.append((layers[L], x * G, y * G))
        for n2, ids in self.routed.items():
            if n2 == net or self.nname[n2] in self.plane:
                continue
            for iid in ids:
                it = self.items[iid]
                bx = it.bbox
                for L, x, y in pts:
                    if (L in it.layers and bx[0] - R <= x <= bx[2] + R and bx[1] - R <= y <= bx[3] + R
                            and it.dist(np.array([x]), np.array([y]))[0] < R):
                        hit.add(n2)
                        break
                if n2 in hit:
                    break
        return hit

    def bump_history(self, layers, path):
        N, N2, k = self.N, self.N2, HIST_R
        for s in path:
            L, r = divmod(s, N2)
            y, x = divmod(r, N)
            h = self.hist[layers[L]][max(0, y - k):y + k + 1, max(0, x - k):x + k + 1]
            np.minimum(h + HIST_STEP, HIST_MAX, out=h)

    def run(self, order, rounds=3, on_round=None):
        t0 = time.time()
        rips_total = {}
        failed = {}
        for rnd in range(rounds):
            todo = order if rnd == 0 else [n for n in order if n in failed]
            if not todo:
                break
            f, r = self._run(todo, t0)
            failed = f
            for k, v in r.items():
                rips_total[k] = rips_total.get(k, 0) + v
            print("round %d: %d nets with islands left %s (%.0fs)" % (rnd + 1, len(failed),
                  sorted(self.nname[n] for n in failed), time.time() - t0), flush=True)
            if on_round:                          # save the board so far: a stopped run still leaves a result
                on_round(rips_total, time.time() - t0)
        return failed, rips_total, time.time() - t0

    def _run(self, order, t0):
        q = deque(order)
        rips = {}
        failed = {}
        done = 0
        while q:
            net = q.popleft()
            cls = self.net_class(self.nname[net])
            guard = 0
            dead = set()                            # islands of this net found unreachable: skip, route the rest
            while guard < 400:
                guard += 1
                r = self.connect_once(net, cls, dead=frozenset(dead))
                if r == "done":
                    if dead:
                        failed[net] = "unreachable island"
                    else:
                        failed.pop(net, None)
                    done += 1
                    if done % 20 == 0:
                        print("  %d nets done, %d queued, %d rip-ups, %.0fs" % (done, len(q), sum(rips.values()), time.time() - t0), flush=True)
                    break
                if r == "routed":
                    continue
                src = self.last_src
                r2 = self.connect_once(net, cls, soft=True, dead=frozenset(dead))
                vic = self.victims(net, cls, r2[1]) if r2[1] else set()
                if vic and HIST_STEP:
                    self.bump_history(cls["layers"], r2[1])
                vic = {v for v in vic if rips.get(v, 0) < 10}
                if not vic:
                    dead |= set(src)
                    pads = sorted({"%s.%s" % (self.items[i].pad["ref"], self.items[i].pad.get("pin", "")) for i in src
                                   if self.items[i].pad})
                    print("    %s: island %s unreachable%s" % (self.nname[net], pads[:4] or "(no pad)",
                          "" if r2[1] is None else " (path only through capped nets)"), flush=True)
                    continue
                for v in vic:
                    rips[v] = rips.get(v, 0) + 1
                    self.remove_net(v)
                    if v not in q:
                        q.append(v)
                r3 = self.connect_once(net, cls, dead=frozenset(dead))
                if r3 == "routed" or r3 == "done":
                    continue
                dead |= set(src)
                continue
        for n in list(failed):                      # a later rip-up may have re-queued and finished it
            g, pl = self.islands(n)
            if (not g) if pl else len(g) <= 1:
                failed.pop(n)
        return failed, rips


def repair_set(data, drc_path, power, rail, gate, plane):
    """Nets to route again: any net named in a DRC violation or unconnected item, power/rail nets on a layer
    their class does not allow (or below the inner-layer floor), and checked nets below their width floor."""
    import re
    nets = set()
    if os.path.exists(drc_path):
        d = json.load(open(drc_path))
        for v in d["violations"] + d["unconnected_items"]:
            for i in v["items"]:
                m = re.search(r"\[([^\]]+)\]", i["description"])
                if m:
                    nets.add(m.group(1))
    for t in data["tracks"]:
        n, L, w = t["net"], t["layer"], t["w"]
        six = len(SIG) > 3
        if n in power and (L in PLANES or (L not in OUTER and (not six or w < WID[5] - 1e-6))):
            nets.add(n)
        if n in rail and (L in PLANES or (L not in OUTER and w < (WID[2] if six else WID[4]) - 1e-6)):
            nets.add(n)
        if n in gate and L in OUTER and w < WID[2] - 1e-6:
            nets.add(n)                             # neck-downs are re-made by this router within its rule
    return sorted(nets - set(plane))


def main():
    out = sys.argv[1]
    max_expand = int(sys.argv[sys.argv.index("--max-expand") + 1]) if "--max-expand" in sys.argv else 400000
    data = json.load(open(os.path.join(out, "route_in.json")))
    if data.get("signal_via"):                      # BC46 small-via variant: the signal via from the board build
        VIAS["s"] = tuple(data["signal_via"])
    n_cu = data.get("copper_layers", 4)
    cu = ["F.Cu"] + ["In%d.Cu" % k for k in range(1, n_cu - 1)] + ["B.Cu"]
    PLANES[:] = [L for L in cu if L in data["plane_nets"]]
    global CLR_OUT, WID1_OUT, CLR_BIG
    orl = data.get("outer_rules")                  # 1 oz outer copper: thinner signal tracks and clearance outside
    if orl:
        CLR_OUT, WID1_OUT = orl["clearance"], orl["track"]
        CLR_BIG = orl.get("class_clearance")
        global RAIL_AS_SIGNAL
        RAIL_AS_SIGNAL = bool(orl.get("rail_as_signal"))
    SIG[:] = [L for L in cu if L not in data["plane_nets"]]
    repair = "--repair" in sys.argv
    req = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "docs", "requirements.json")))
    letter = data["board"]["name"].split("-")[-1].lower()
    data["gate_nets"] = req["boards"].get(letter, {}).get("power_nets_min_width_mm", {}).get("nets", [])
    t = time.time()
    rip = []
    if repair:
        rip = repair_set(data, os.path.join(out, "drc.json"), set(data["power_nets"]), set(data["rail_nets"]),
                         set(data["gate_nets"]), set(data["plane_nets"].values()))
        print("repair: routing again %s" % rip, flush=True)
    R = Router(data, max_expand, rip)
    print("grid %dx%d, %d items loaded in %.1fs" % (R.N, R.N, len(R.items), time.time() - t))
    nets = [n for n in R.nid if not n.startswith("unconnected-")]
    pads = {}
    for p in data["pads"]:
        if p["net"]:
            pads.setdefault(p["net"], []).append((p["x"], p["y"]))

    def span(n):
        xs = [a for a, b in pads.get(n, [])]
        ys = [b for a, b in pads.get(n, [])]
        return (max(xs) - min(xs) + max(ys) - min(ys)) if xs else 0

    power = sorted([n for n in nets if n in R.power and n not in R.plane], key=span)
    rail = [n for n in nets if n in R.rail]
    plane = [n for n in nets if n in R.plane]
    sig = sorted([n for n in nets if n not in R.power and n not in R.rail and n not in R.plane], key=span)
    # nets on parts with a no-via area (fine-pitch LGA) go first: their escape channels are the scarcest
    tight = {a.get("ref") for a in data["areas"] if a["no_vias"] and a.get("ref")}
    first = sorted({p["net"] for p in data["pads"] if p["ref"] in tight and p["net"] in R.nid
                    and not p["net"].startswith("unconnected-")} - set(plane), key=span)
    rest = lambda lst: [n for n in lst if n not in first]
    order = [R.nid[n] for n in first + plane + rest(power) + rest(rail) + rest(sig)]
    if "--only" in sys.argv:                       # diagnosis: route just these nets on the empty board
        keep = set(sys.argv[sys.argv.index("--only") + 1].split(","))
        order = [k for k in order if R.nname[k] in keep]
        nets = [n for n in nets if n in keep]
    if repair:
        order = [n for n in order if R.nname[n] in R.rip]
    print("first (parts with no-via areas %s): %s" % (sorted(tight), first), flush=True)
    rounds = int(sys.argv[sys.argv.index("--rounds") + 1]) if "--rounds" in sys.argv else 3

    def write_out(rips, dt):
        tracks, vias = [], []
        touched = set(R.rip) | {R.nname[k] for k in rips}       # nets whose copper this run replaces
        for net, ids in R.routed.items():
            if repair and R.nname[net] not in touched:
                continue
            for iid in ids:
                it = R.items[iid]
                if it.kind == "seg":
                    x1, y1, x2, y2, w = it.geo
                    tracks.append({"net": R.nname[net], "layer": it.layers[0], "w": w,
                                   "x1": round(x1, 4), "y1": round(y1, 4), "x2": round(x2, 4), "y2": round(y2, 4)})
                else:
                    d = 2 * it.geo[2]
                    vias.append({"net": R.nname[net], "x": round(it.geo[0], 4), "y": round(it.geo[1], 4),
                                 "d": round(d, 3), "drill": round(2 * it.drill, 3)})
        unrouted = {}
        for n in nets:
            nid = R.nid[n]
            groups, plane = R.islands(nid)
            left = len(groups) - (0 if plane else 1)
            if left > 0:
                unrouted[n] = left
        json.dump({"replace_nets": sorted(touched) if repair else [], "tracks": tracks, "vias": vias, "unrouted": unrouted, "ripups": {R.nname[k]: v for k, v in rips.items()}},
                  open(os.path.join(out, "route_out.json"), "w"), indent=0)
        print("routed in %.0fs: %d tracks, %d vias; rip-ups %d; unrouted islands: %s"
              % (dt, len(tracks), len(vias), sum(rips.values()), unrouted or "none"))
        return unrouted

    failed, rips, dt = R.run(order, rounds, on_round=write_out)
    unrouted = write_out(rips, dt)
    return 1 if unrouted else 0


if __name__ == "__main__":
    sys.exit(main())
