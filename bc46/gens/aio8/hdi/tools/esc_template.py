"""ESC power stages routed first (Generation 7, study/GAP_ANALYSIS.md), as a layout engineer routes each
channel's power stage before anything else.

    <kicad python> tools/esc_template.py <gen dir>        (after pcb_build place + extract, before dsn)

- Power-stage parts per cell: the FD6288, gate resistors, bootstrap diodes and caps, VDRV parts and the three FETs
  (ESC 1's set; the other cells' sets are found by the cell transform from gen/esc_band.json and checked part by
  part: footprint, side, position within 0.01 mm, pad nets E1_ -> En_). Any mismatch stops with the board unchanged.
- Nets routed: driver to gate resistors to FET gates (HO, GH, LO, GL), bootstrap (VB), VDRV, and the phase node
  between FET, bootstrap cap and driver VS pin (PH). Pads of these nets outside the power stage (back-EMF divider,
  motor pad, MCU) are obstacles here; Freerouting connects them later.
- Each cell is routed by gen/route_grid.py inside its own box (keepouts outside), with its real surroundings, one
  cell after another. A copy of ESC 1's routing was tried first and clashed (each cell's MCU group and fan-out
  differ). Hole rule as copper clearance, as in tools/finish.sh. The copper is locked; the DSN export makes it
  protected wiring.
- KiCad DRC then names any violation the placed board did not have; the power-stage items in it are removed and
  DRC runs again. tpl/template.json records the result.
"""
import json
import math
import os
import re
import subprocess
import sys

import pcbnew

GEN = os.path.abspath(sys.argv[1])
CAD = os.path.join(GEN, "cad")
PCB = os.path.join(CAD, "BC46.kicad_pcb")
HERE = os.path.dirname(os.path.abspath(__file__))
ROUTER = os.path.join(HERE, "..", "gen", "route_grid.py")
MM, TO = pcbnew.FromMM, pcbnew.ToMM
OX = OY = 100.0
KINDS = ("HO", "LO", "GH_", "GL_", "VB_", "PH_")


def tnets(n):
    return {"E%d_%s%s" % (n, k, ph) for k in KINDS for ph in "ABC"} | {"E%d_VDRV" % n}


board = pcbnew.LoadBoard(PCB)
fps = {f.GetReference(): f for f in board.GetFootprints()}
pos = lambda f: (TO(f.GetPosition().x) - OX, TO(f.GetPosition().y) - OY)
rot = lambda f: int(round(f.GetOrientationDegrees())) % 360


def driver(n):
    return next(r for r, f in fps.items() if f.GetValue() == "FD6288Q" and any(p.GetNetname() == "E%d_VDRV" % n for p in f.Pads()))


def is_template(r, n):
    f = fps[r]
    nets = {p.GetNetname() for p in f.Pads()}
    if r.startswith(("P", "U")) and r != driver(n):
        return False
    if any(x.startswith("E%d_FB" % n) for x in nets):            # back-EMF divider: placed per cell
        return False
    return bool(nets & tnets(n))


T1 = sorted(r for r in fps if is_template(r, 1))
d1 = fps[driver(1)]
xf, refmap = {}, {1: {r: r for r in T1}}
for n in (2, 3, 4):
    dn = fps[driver(n)]
    (x1, y1), (xn, yn) = pos(d1), pos(dn)
    turn = (rot(dn) - rot(d1)) % 360
    if turn == 0:
        f = (lambda dx, dy: lambda x, y: (x + dx, y + dy))(xn - x1, yn - y1)
    elif turn == 180:
        f = (lambda sx, sy: lambda x, y: (sx - x, sy - y))(x1 + xn, y1 + yn)
    else:
        sys.exit("ESC %d driver turned %d degrees from ESC 1: not a copy" % (n, turn))
    xf[n] = (f, turn)
    m = {}
    for r in T1:
        tx, ty = f(*pos(fps[r]))
        hit = [k for k, g in fps.items() if g.GetFPIDAsString() == fps[r].GetFPIDAsString() and g.IsFlipped() == fps[r].IsFlipped()
               and math.hypot(pos(g)[0] - tx, pos(g)[1] - ty) < 0.01 and (rot(g) - rot(fps[r]) - turn) % 180 == 0]
        if len(hit) != 1:
            sys.exit("ESC %d has no copy of %s at %.3f,%.3f: template not applied" % (n, r, tx, ty))
        m[r] = hit[0]
        nc = lambda s: "" if s.startswith("unconnected-") else s
        a = {p.GetNumber(): nc(p.GetNetname()).replace("E1_", "E%d_" % n) for p in fps[r].Pads()}
        b = {p.GetNumber(): nc(p.GetNetname()) for p in fps[hit[0]].Pads()}
        if a != b:
            sys.exit("ESC %d: %s pads %s differ from %s's %s" % (n, hit[0], b, r, a))
    refmap[n] = m
xf[1] = (lambda x, y: (x, y), 0)
print("template: %d parts per cell (%s); transforms checked for ESC 2-4" % (len(T1), " ".join(T1)))

data = json.load(open(os.path.join(CAD, "route_in.json")))
mine = {n: set(refmap[n].values()) for n in refmap}


def box(n, m=1.5):
    xs = [p["x"] for p in data["pads"] if p["ref"] in mine[n]]
    ys = [p["y"] for p in data["pads"] if p["ref"] in mine[n]]
    return (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)


def inside(b, x, y):
    return b[0] <= x <= b[2] and b[1] <= y <= b[3]


inv = {}
for n in (2, 3, 4):
    f, turn = xf[n]
    if turn == 180:
        inv[n] = f                                            # a point reflection is its own inverse
    else:
        ox, oy = f(0.0, 0.0)
        inv[n] = (lambda ox, oy: lambda x, y: (x - ox, y - oy))(ox, oy)
# Per-cell routing (15 Dec 2026): a copy of ESC 1's routing clashed in the other cells (each cell's MCU group and
# fan-out differ), and routing ESC 1 against all four cells' obstacles left 11 of 19 nets open. So each cell's
# power stage is routed on its own, with its real surroundings, inside its own box; cells go one after another and
# each sees the copper of the cells before it.
real_via = list(data["signal_via"])
W, H = data["board"]["size"]
sig = ["F.Cu"] + ["In%d.Cu" % k for k in range(1, data["copper_layers"] - 1)] + ["B.Cu"]
TPL = os.path.join(GEN, "tpl")
os.makedirs(TPL, exist_ok=True)
added, summary = {}, {}
new_tracks, new_vias = [], []
for n in (1, 2, 3, 4):
    own = tnets(n)
    pads = []
    for p in data["pads"]:
        q = dict(p)
        if q["net"] in own and q["ref"] not in mine[n]:
            q["net"] = ""                                     # outside the power stage: an obstacle here
        pads.append(q)
    vias = [dict(v) for v in data["vias"] + new_vias]
    for v in vias:
        v["d"] = max(v["d"], round(v["drill"] + 2 * (0.25 - 0.10) + 0.01, 3))
    bn = box(n, 0.3)
    ko = [(0, 0, W, bn[1]), (0, bn[3], W, H), (0, bn[1], bn[0], bn[3]), (bn[2], bn[1], W, bn[3])]
    areas = list(data["areas"]) + [{"ref": "", "layers": sig, "no_tracks": True, "no_vias": True,
                                    "poly": [[[r[0], r[1]], [r[2], r[1]], [r[2], r[3]], [r[0], r[3]]]]} for r in ko if r[2] > r[0] and r[3] > r[1]]
    syn = dict(data, pads=pads, tracks=data["tracks"] + new_tracks, vias=vias, areas=areas,
               signal_via=[max(0.40, real_via[0]), real_via[1]],
               outer_rules=dict(data.get("outer_rules") or {}, class_clearance=0.15))
    json.dump(syn, open(os.path.join(TPL, "route_in.json"), "w"))
    nets = sorted(own & {p["net"] for p in pads})
    r = subprocess.run(["nice", "python3", ROUTER, TPL, "--only", ",".join(nets), "--rounds", "3", "--max-expand", "400000"],
                       capture_output=True, text=True)
    out = json.load(open(os.path.join(TPL, "route_out.json")))
    summary[n] = {"tracks": len(out["tracks"]), "vias": len(out["vias"]), "unrouted": out["unrouted"]}
    print("ESC %d: %d nets in %.1f,%.1f-%.1f,%.1f: %d tracks, %d vias; unrouted %s"
          % ((n, len(nets)) + tuple(bn) + (len(out["tracks"]), len(out["vias"]), out["unrouted"] or "none")), flush=True)
    for k, t in enumerate(out["tracks"]):
        tr = pcbnew.PCB_TRACK(board)
        tr.SetStart(pcbnew.VECTOR2I(MM(t["x1"] + OX), MM(t["y1"] + OY)))
        tr.SetEnd(pcbnew.VECTOR2I(MM(t["x2"] + OX), MM(t["y2"] + OY)))
        tr.SetWidth(MM(t["w"]))
        tr.SetLayer(getattr(pcbnew, t["layer"].replace(".", "_")))
        tr.SetNet(board.FindNet(t["net"]))
        tr.SetLocked(True)
        board.Add(tr)
        added[tr.m_Uuid.AsString()] = (n, "t", k)
        new_tracks.append(t)
    for k, v in enumerate(out["vias"]):
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I(MM(v["x"] + OX), MM(v["y"] + OY)))
        via.SetWidth(MM(real_via[0]))
        via.SetDrill(MM(v["drill"]))
        via.SetNet(board.FindNet(v["net"]))
        via.SetLocked(True)
        board.Add(via)
        added[via.m_Uuid.AsString()] = (n, "v", k)
        new_vias.append(dict(v, d=real_via[0]))
pcbnew.ZONE_FILLER(board).Fill(board.Zones())
board.Save(PCB)

# DRC guard: power-stage items in a violation the placed board did not have are removed; DRC again.
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
before = {key(v) for v in json.load(open(os.path.join(CAD, "drc_placed.json")))["violations"]}
removed = set()
for rnd in range(4):
    js = os.path.join(TPL, "drc.json")
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--severity-error", "-o", js, PCB], capture_output=True)
    d = json.load(open(js))
    bad = {added[i["uuid"]] for v in d["violations"] if key(v) not in before for i in v["items"] if i["uuid"] in added}
    print("DRC round %d: %d violations, %d new; template items to drop: %d" %
          (rnd + 1, len(d["violations"]), sum(key(v) not in before for v in d["violations"]), len(bad)))
    if not bad:
        break
    removed |= bad
    board = pcbnew.LoadBoard(PCB)
    for t in list(board.GetTracks()):
        u = t.m_Uuid.AsString()
        if u in added and added[u] in removed:
            board.Remove(t)
    pcbnew.ZONE_FILLER(board).Fill(board.Zones())
    board.Save(PCB)
kept_t = len(new_tracks) - sum(1 for k in removed if k[1] == "t")
kept_v = len(new_vias) - sum(1 for k in removed if k[1] == "v")
json.dump({"parts_esc1": T1, "cells": summary, "tracks_kept": kept_t, "vias_kept": kept_v, "dropped": sorted(removed)},
          open(os.path.join(TPL, "template.json"), "w"), indent=1)
print("power stages kept: %d tracks, %d vias in 4 cells; dropped %d" % (kept_t, kept_v, len(removed)))
