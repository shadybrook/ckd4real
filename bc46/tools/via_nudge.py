"""Guarded via nudge for BC46 routed boards (Generation 4, 15 Dec 2026).

Moves router-placed vias that sit in a KiCad hole_clearance or clearance violation by up to --rmax mm, dragging
the ends of their own tracks along. KiCad's DRC is the referee: vias are tried in batches (well apart), the board
is saved and checked with zones refilled, and a move is kept only if the violations that name that via or its
tracks go down and the via picks up no unconnected item it did not have before. Builder vias (those already on
the placed board: fan-out, QFN escapes, power fields) never move. The idea comes from OpenAIO's via_nudge pass
(study/research/OPENDRONE_PROCESS.md); this code is written fresh.

  KiCad python: tools/via_nudge.py <board.kicad_pcb> <placed.kicad_pcb> [--rmax 0.25] [--rounds 80]
The board is edited in place: run it on a copy whose folder holds the project (.kicad_pro / .kicad_dru).
Writes <board>.nudge.json with before / after counts and every kept move.
"""
import json, math, os, subprocess, sys, collections
import pcbnew

CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
TYPES = ("hole_clearance", "clearance")
args = sys.argv[1:]
BOARD, PLACED = args[0], args[1]
RMAX = float(args[args.index("--rmax") + 1]) if "--rmax" in args else 0.25
ROUNDS = int(args[args.index("--rounds") + 1]) if "--rounds" in args else 80
SEP = 1.5                                   # mm between vias moved in the same round
NM = 1e6


def drc(save=False):
    out = BOARD + ".drc.json"
    cmd = [CLI, "pcb", "drc", "--format", "json", "--severity-error", "--refill-zones", "-o", out, BOARD]
    if save:
        cmd.insert(-1, "--save-board")
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    d = json.load(open(out))
    seen, viol = set(), []
    for v in d["violations"]:                # KiCad reports one entry per layer: keep one per item set
        k = (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
        if k not in seen:
            seen.add(k); viol.append(v)
    return viol, d["unconnected_items"]


def counts(viol, unc, ids):
    """Violations (every type: a move must not short) and unconnected items that name the via or its tracks, as
    sets of keys, so a move that clears two errors but makes a new one is seen as making a new one."""
    key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
    nv = {key(v) for v in viol if any(i["uuid"] in ids for i in v["items"])}
    nu = {key(u) for u in unc if any(i["uuid"] in ids for i in u["items"])}
    return nv, nu


placed = pcbnew.LoadBoard(PLACED)
fixed = {(round(v.GetPosition().x / 1000), round(v.GetPosition().y / 1000)) for v in placed.GetTracks()
         if v.Type() == pcbnew.PCB_VIA_T}
del placed

board = pcbnew.LoadBoard(BOARD)
vias, tracks = {}, []
for t in board.GetTracks():
    if t.Type() == pcbnew.PCB_VIA_T:
        vias[t.m_Uuid.AsString()] = t
    elif t.Type() == pcbnew.PCB_TRACE_T:
        tracks.append(t)


def attached(v):
    p, n = v.GetPosition(), v.GetNetCode()
    out = []
    for t in tracks:
        if t.GetNetCode() != n:
            continue
        for end in ("start", "end"):
            q = t.GetStart() if end == "start" else t.GetEnd()
            if abs(q.x - p.x) < 1000 and abs(q.y - p.y) < 1000:
                out.append((t, end))
    return out


viol0, unc0 = drc()
base = {"violations": collections.Counter(v["type"] for v in viol0), "unconnected": len(unc0)}

# candidates: router vias named in a hole / copper clearance violation, with the direction away from the partner
cand = {}
for v in viol0:
    if v["type"] not in TYPES:
        continue
    for i in v["items"]:
        u = i["uuid"]
        if u not in vias:
            continue
        p = vias[u].GetPosition()
        if (round(p.x / 1000), round(p.y / 1000)) in fixed:
            continue
        others = [j["pos"] for j in v["items"] if j["uuid"] != u]
        c = cand.setdefault(u, [0.0, 0.0])
        for o in others:
            dx, dy = p.x / NM - o["x"], p.y / NM - o["y"]
            L = math.hypot(dx, dy) or 1.0
            c[0] += dx / L; c[1] += dy / L

state = {}
for u, (ax, ay) in cand.items():
    a0 = math.atan2(ay, ax) if (ax or ay) else 0.0
    radii = [r for r in (0.025, 0.05, 0.075, 0.10, 0.15, 0.20, 0.25) if r <= RMAX + 1e-9]
    offs = [(r, a0 + k * math.pi / 4) for r in radii for k in (0, 1, -1, 2, -2, 3, -3, 4)]
    v = vias[u]
    ids = {u} | {t.m_Uuid.AsString() for t, _ in attached(v)}
    nv, nu = counts(viol0, unc0, ids)
    state[u] = {"home": v.GetPosition(), "offs": offs, "best": nv, "unc": nu, "ids": ids, "moved": None}


def move(u, pos):
    v = vias[u]
    for t, end in attached(v):
        (t.SetStart if end == "start" else t.SetEnd)(pos)
    v.SetPosition(pos)


kept, rnd = [], 0
while rnd < ROUNDS:
    live = [u for u, s in state.items() if s["best"] and s["offs"]]
    if not live:
        break
    rnd += 1
    batch, pts = [], []
    for u in live:
        p = vias[u].GetPosition()
        if all(math.hypot((p.x - q.x) / NM, (p.y - q.y) / NM) >= SEP for q in pts):
            batch.append(u); pts.append(p)
    trial = {}
    for u in batch:
        s = state[u]
        r, a = s["offs"].pop(0)
        h = s["home"]
        trial[u] = vias[u].GetPosition()
        move(u, pcbnew.VECTOR2I(int(h.x + r * NM * math.cos(a)), int(h.y + r * NM * math.sin(a))))
    pcbnew.SaveBoard(BOARD, board)
    viol, unc = drc()
    acc = 0
    for u in batch:
        s = state[u]
        nv, nu = counts(viol, unc, s["ids"])
        if nv < s["best"] and nu <= s["unc"]:          # strict subset: fewer errors and none new
            s["best"], s["unc"], s["moved"] = nv, nu, vias[u].GetPosition()
            acc += 1
        else:
            move(u, trial[u])
    pcbnew.SaveBoard(BOARD, board)
    print("round %d: tried %d, kept %d, left %d" % (rnd, len(batch), acc,
          sum(1 for s in state.values() if s["best"] and s["offs"])), flush=True)

viol1, unc1 = drc(save=True)
for u, s in state.items():
    if s["moved"] is not None:
        h, m = s["home"], s["moved"]
        kept.append({"via": u, "net": vias[u].GetNetname(), "from": [h.x / NM, h.y / NM], "to": [m.x / NM, m.y / NM],
                     "dist_mm": round(math.hypot((m.x - h.x) / NM, (m.y - h.y) / NM), 3), "left": len(s["best"])})
after = {"violations": collections.Counter(v["type"] for v in viol1), "unconnected": len(unc1)}
rep = {"before": base, "after": after, "candidates": len(state), "kept": kept, "rounds": rnd, "rmax": RMAX}
json.dump(rep, open(BOARD + ".nudge.json", "w"), indent=1)
print("before", dict(base["violations"]), "unconnected", base["unconnected"])
print("after ", dict(after["violations"]), "unconnected", after["unconnected"], "| moved", len(kept), "of", len(state))
if after["unconnected"] > base["unconnected"]:
    print("WARNING: unconnected rose")
