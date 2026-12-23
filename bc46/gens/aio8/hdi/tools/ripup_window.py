"""Windowed rip-up and reroute (21 Dec 2026, study/SPLIT.md "Windowed rip-up"): the industry finish for the last
opens. For one open at a time, everything on the board stays fixed except the router copper inside a small window
round that open; Freerouting may rip that copper up and route it again (its own rip-up and push-and-shove), plus
the open itself. A whole-board unprotect (tools/fr_continue.sh, fc5) gave nothing: too much freedom, no focus.
    python3 tools/ripup_window.py <gen id> <start dir> [--margins 1.5,3] [--passes 4] [--only NET,NET]
Never movable, anywhere: builder copper (on fr/placed.kicad_pcb: fan-outs, escapes, via fields), nets with builder
or locked copper (tools/handroute.py locked_nets: power, via fields, the ESC template), RF_NETS, HSE_IN / HSE_OUT.
Such a net may still be the target: its copper stays fixed and only new copper is added.
Accept (KiCad DRC decides): fewer unconnected, no more violations of any type, and on an ESC board
loop/check_esc_current.py still PASS. Each kept board is the start of the next try; rejected tries are kept as
gens/<id>/rw_try_<n>/ only with --keep. gens/<id>/rw/ = best so far, rw/ripup.json = every try.
"""
import argparse, collections, json, math, os, re, shutil, subprocess, sys, time

ap = argparse.ArgumentParser()
ap.add_argument("id"); ap.add_argument("start")
ap.add_argument("--margins", default="1.5,3"); ap.add_argument("--passes", type=int, default=4)
ap.add_argument("--only", default=""); ap.add_argument("--rounds", type=int, default=2)
ap.add_argument("--keep", action="store_true")
a = ap.parse_args()
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
G = os.path.join("gens", a.id)
KPY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"),
       os.path.abspath("tools/kpy.py")]
FR = os.path.expanduser("~/100xDevs/flight-computer/tools/freerouting-2.6.0/freerouting-cli")
SLOTS = os.path.join("gens", ".frslots")
ENV = dict(os.environ, KICAD_FPLIB=os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints"))
PART = open(os.path.join(G, "gen", "board_part")).read().strip() if os.path.exists(os.path.join(G, "gen", "board_part")) else "aio"
best, tmp = os.path.join(G, "rw"), os.path.join(G, "rw_try")
shutil.rmtree(best, ignore_errors=True)
shutil.copytree(os.path.join(G, a.start), best)
for f in ("ripup.json", "board.ses"):
    if os.path.exists(os.path.join(best, f)):
        os.remove(os.path.join(best, f))
FIXED_EXTRA = {"HSE_IN", "HSE_OUT"}
HAND_ONLY = {"HSE_IN", "HSE_OUT"}


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, env=ENV, **kw)


def drc(d):
    run(["sh", "tools/drc.sh", os.path.join(d, "BC46.kicad_pcb"), os.path.join(d, "drc.json")])
    return json.load(open(os.path.join(d, "drc.json")))


cnt = lambda d: collections.Counter(v["type"] for v in d["violations"])
net_of = lambda u: (re.search(r"\[([^\]]+)\]", u["items"][0]["description"]) or [None, None])[1]


def locked_nets(d):
    txt = open(os.path.join(d, "BC46.kicad_pcb")).read()
    nl = json.load(open(os.path.join(G, "cad", "netlist.json")))
    power = {f[0] for f in nl.get("via_fields", [])} | {z[1] for z in nl.get("power_zones", [])}
    lk = {m.group(2) for m in re.finditer(r'\((?:via|segment|arc)\b((?:(?!\n\t\().)*?)\(locked yes\)(?:(?!\n\t\().)*?\(net "([^"]*)"\)', txt, re.S)}
    rf = set()
    src = open(os.path.join(G, "gen", "bc46.py")).read()
    m = re.search(r"^RF_NETS = (\{[^}]*\})", src, re.M)
    if m:
        rf = set(eval(m.group(1)))
    return power | lk | rf | FIXED_EXTRA | {"GND"}


def builder_keys():
    """Builder copper on the placed board, as DSN keys (um, y negated, 2 um grid), like tools/dsn_unprotect.py."""
    code = r'''
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); out = {"v": [], "s": []}
for t in b.GetTracks():
    n = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition(); out["v"].append([n, p.x / 1000.0, -p.y / 1000.0])
    else:
        s, e = t.GetStart(), t.GetEnd()
        out["s"].append([n, b.GetLayerName(t.GetLayer()), s.x / 1000.0, -s.y / 1000.0, e.x / 1000.0, -e.y / 1000.0])
print(json.dumps(out))
'''
    r = run(KPY + ["-", os.path.join(G, "fr", "placed.kicad_pcb")], input=code)
    d = json.loads(r.stdout.strip().splitlines()[-1])
    return d


BK = builder_keys()
q = lambda x, y: (round(x / 2), round(y / 2))
BV = {(n,) + q(x, y) for n, x, y in BK["v"]}
BS = {(n, l) + tuple(sorted([q(x1, y1), q(x2, y2)])) for n, l, x1, y1, x2, y2 in BK["s"]}


def is_builder_seg(n, l, p1, p2):
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            k = (n, l) + tuple(sorted([(q(*p1)[0] + i, q(*p1)[1] + j), (q(*p2)[0] + i, q(*p2)[1] + j)]))
            if k in BS:
                return True
    return False


def is_builder_via(n, x, y):
    return any((n, q(x, y)[0] + i, q(x, y)[1] + j) in BV for i in (-1, 0, 1) for j in (-1, 0, 1))


def seg_in_box(p1, p2, box):
    x0, y0, x1, y1 = box
    L = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
    k = max(1, int(L / 50))                     # sample every 50 um
    for i in range(k + 1):
        x = p1[0] + (p2[0] - p1[0]) * i / k
        y = p1[1] + (p2[1] - p1[1]) * i / k
        if x0 <= x <= x1 and y0 <= y <= y1:
            return True
    return False


def window_dsn(dsn, box, target, fixed):
    """Mark movable ((type route)) the router copper of non-fixed nets inside box (DSN um), the rest stays protect."""
    s = open(dsn).read()
    w = s.index("(wiring")
    head, wiring = s[:w], s[w:]
    freed = [0]

    def wire(m):
        layer, pts, net = m.group(1), [float(v) for v in m.group(2).split()], m.group(3).strip('"')
        xy = list(zip(pts[1::2], pts[2::2]))
        if net in fixed or len(xy) < 2:
            return m.group(0)
        if not any(seg_in_box(xy[i], xy[i + 1], box) for i in range(len(xy) - 1)):
            return m.group(0)
        if len(xy) == 2 and is_builder_seg(net, layer, xy[0], xy[1]):
            return m.group(0)
        freed[0] += 1
        return m.group(0).replace("(type protect)", "(type route)")

    def via(m):
        x, y, net = float(m.group(1)), float(m.group(2)), m.group(3).strip('"')
        if net in fixed or not (box[0] <= x <= box[2] and box[1] <= y <= box[3]) or is_builder_via(net, x, y):
            return m.group(0)
        freed[0] += 1
        return m.group(0).replace("(type protect)", "(type route)")

    wiring = re.sub(r"\(wire \(path (\S+) ([-\d.\s]+)\)\(net ([^)]+)\)\(type protect\)\)", wire, wiring)
    wiring = re.sub(r'\(via "[^"]+"\s+([-\d.]+) ([-\d.]+) \(net ([^)]+)\)\(type protect\)\)', via, wiring)
    open(dsn, "w").write(head + wiring)
    return freed[0]


DROP_POURS = r'''
import json, os, sys, pcbnew
out = sys.argv[1]
nl = json.load(open(os.path.join(out, "netlist.json")))
b = pcbnew.LoadBoard(os.path.join(out, "BC46.kicad_pcb"))
drop = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() == 1
        and nl.get("pours_after", {}).get(b.GetLayerName(z.GetLayer())) == z.GetNetname()]
for z in drop:
    b.Remove(z)
b.Save(os.path.join(out, "BC46.kicad_pcb"))
print("dropped %d" % len(drop))
'''


def slot():
    os.makedirs(SLOTS, exist_ok=True)
    while True:
        try:
            os.mkdir(os.path.join(SLOTS, "1"))
            open(os.path.join(SLOTS, "1", "owner"), "w").write(a.id + "-rw")
            return os.path.join(SLOTS, "1")
        except FileExistsError:
            time.sleep(20)


def esc_ok(d):
    if PART != "esc":
        return True, ""
    r = run(KPY + ["loop/check_esc_current.py", os.path.join(d, "BC46.kicad_pcb")])
    last = (r.stdout.strip().splitlines() or [""])[-1]
    return ("PASS" in last and "FAIL" not in last), last


def try_open(u, margin, cur):
    target = net_of(u)
    p1, p2 = u["items"][0]["pos"], u["items"][1]["pos"]
    # DSN: um, y negated
    xs, ys = [p1["x"] * 1000, p2["x"] * 1000], [-p1["y"] * 1000, -p2["y"] * 1000]
    m = margin * 1000
    box = (min(xs) - m, min(ys) - m, max(xs) + m, max(ys) + m)
    shutil.rmtree(tmp, ignore_errors=True)
    shutil.copytree(best, tmp)
    for f in ("board.ses", "board.dsn", "ripup.json"):
        if os.path.exists(os.path.join(tmp, f)):
            os.remove(os.path.join(tmp, f))
    run(KPY + ["-", tmp], input=DROP_POURS)
    r = run(["nice"] + KPY + [os.path.join(G, "gen", "pcb_build.py"), "dsn", tmp, "BC46"])
    if not os.path.exists(os.path.join(tmp, "board.dsn")):
        return None, {"error": "dsn: " + r.stdout[-300:] + r.stderr[-300:]}
    freed = window_dsn(os.path.join(tmp, "board.dsn"), box, target, FIXED)
    sl = slot()
    try:
        run(["nice", "-n", "10", FR, "-de", os.path.join(tmp, "board.dsn"), "-do", os.path.join(tmp, "board.ses"),
             "-mp", str(a.passes), "-mt", "4", "--router.automatic_neckdown=false",
             "--router.optimizer.enabled=false", "--router.fanout.enabled=false"], timeout=1800)
    except subprocess.TimeoutExpired:
        pass
    finally:
        shutil.rmtree(sl, ignore_errors=True)
    if not os.path.exists(os.path.join(tmp, "board.ses")) or os.path.getsize(os.path.join(tmp, "board.ses")) == 0:
        return None, {"freed": freed, "error": "no session"}
    r = run(["nice"] + KPY + ["gen/pcb_build.py", "merge", tmp, "BC46"])
    run(KPY + ["tools/dangling.py", os.path.join(tmp, "BC46.kicad_pcb")])
    d = drc(tmp)
    rec = {"freed": freed, "after": len(d["unconnected_items"]), "new_violations": dict(cnt(d) - cnt(cur))}
    ok = rec["after"] < len(cur["unconnected_items"]) and not rec["new_violations"]
    if ok:
        eok, line = esc_ok(tmp)
        rec["esc_current"] = line
        ok = eok
    return (d if ok else None), rec


cur = drc(best)
FIXED = locked_nets(best)
start_n, log = len(cur["unconnected_items"]), []
margins = [float(v) for v in a.margins.split(",")]
only = set(filter(None, a.only.split(",")))
print("start %s/%s (%s): %d unconnected, violations %s; fixed nets %d" % (a.id, a.start, PART, start_n, dict(cnt(cur)), len(FIXED)), flush=True)
for rnd in range(a.rounds):
    kept_any, tried = False, set()
    while True:
        opens = sorted(cur["unconnected_items"], key=lambda u: math.hypot(u["items"][0]["pos"]["x"] - u["items"][1]["pos"]["x"],
                                                                      u["items"][0]["pos"]["y"] - u["items"][1]["pos"]["y"]))
        key = lambda u: (net_of(u), round(u["items"][0]["pos"]["x"], 2), round(u["items"][0]["pos"]["y"], 2))
        # HAND_ONLY: never a target here (plan 21 Dec 2026): the crystal line is routed by hand, with owner review
        todo = [u for u in opens if key(u) not in tried and (not only or net_of(u) in only) and net_of(u) not in HAND_ONLY]
        if not todo:
            break
        u = todo[0]
        tried.add(key(u))
        L = math.hypot(u["items"][0]["pos"]["x"] - u["items"][1]["pos"]["x"], u["items"][0]["pos"]["y"] - u["items"][1]["pos"]["y"])
        for mg in margins:
            t0 = time.time()
            d, rec = try_open(u, mg, cur)
            rec.update(round=rnd + 1, net=net_of(u), length=round(L, 2), margin=mg, before=len(cur["unconnected_items"]),
                       kept=d is not None, s=round(time.time() - t0))
            log.append(rec)
            print("round %d %-14s %4.1f mm  margin %.1f  freed %s  %s -> %s  %s  (%d s)%s" % (
                rnd + 1, rec["net"], L, mg, rec.get("freed"), rec["before"], rec.get("after"),
                "KEPT" if d else "rejected", rec["s"], ("  " + rec["error"]) if "error" in rec else ""), flush=True)
            if a.keep and not d:
                shutil.copytree(tmp, tmp + "_%d" % len(log))
            if d:
                shutil.rmtree(best)
                shutil.copytree(tmp, best)
                cur, kept_any = d, True
                break
            json.dump({"start": a.start, "start_unconnected": start_n, "now_unconnected": len(cur["unconnected_items"]),
                       "violations": dict(cnt(cur)), "tries": log}, open(os.path.join(best, "ripup.json"), "w"), indent=1)
        json.dump({"start": a.start, "start_unconnected": start_n, "now_unconnected": len(cur["unconnected_items"]),
                   "violations": dict(cnt(cur)), "tries": log}, open(os.path.join(best, "ripup.json"), "w"), indent=1)
    if not kept_any:
        break
shutil.rmtree(tmp, ignore_errors=True)
print("ripup_window %s: %d -> %d unconnected, %d of %d tries kept, violations %s" % (
    a.id, start_n, len(cur["unconnected_items"]), sum(r["kept"] for r in log), len(log), dict(cnt(cur))), flush=True)
