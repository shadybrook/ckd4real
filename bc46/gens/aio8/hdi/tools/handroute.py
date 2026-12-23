"""Scripted hand-routing (16 Dec 2026): route the open nets one at a time, the way a person finishes a board.
    python3 tools/handroute.py <gen id> <start dir> [passes, default 3]
Per try, tools/finish_shove.sh routes ONE net from its pads (gen/route_grid.py repair mode); other signal nets in
its way may be ripped up and routed again (at most SHOVE_MAX_VICTIMS, default 3, for one blocked path, and those
must route again without ripping up anyone), power, rail and plane nets never move (they may be the target). KiCad DRC
decides: a try is kept only if the board has fewer unconnected items and no more violations of any type (the
finisher's own rule), and after the stub clean-up DRC is checked again. Each kept board becomes the start of the
next try. GND is skipped (pour and plane net). Ends after a pass with no kept try.
Works in gens/<id>/hr_try (scratch) and gens/<id>/hr (best so far); the start dir is not changed.
gens/<id>/hr/handroute.json records every try.
"""
import collections, json, os, re, shutil, subprocess, sys, time

ID, START = sys.argv[1], sys.argv[2]
PASSES = int(sys.argv[3]) if len(sys.argv) > 3 else 3
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
G = os.path.join("gens", ID)
PY = os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
best, tmp = os.path.join(G, "hr"), os.path.join(G, "hr_try")
shutil.rmtree(best, ignore_errors=True)
shutil.copytree(os.path.join(G, START), best)


def drc(d):
    subprocess.run(["sh", "tools/drc.sh", os.path.join(d, "BC46.kicad_pcb"), os.path.join(d, "drc.json")],
                   capture_output=True)
    return json.load(open(os.path.join(d, "drc.json")))


def open_nets(d):
    c = collections.Counter()
    for u in d["unconnected_items"]:
        m = re.search(r"\[([^\]]+)\]", u["items"][0]["description"])
        if m and m.group(1) != "GND":
            c[m.group(1)] += 1
    return c


def locked_nets(d):
    """Nets with builder copper (via fields, power pours: netlist.json) or locked copper (the ESC power-stage template). A try routes its
    net again from the pads, so it would drop that copper: esc2 (20 Dec 2026) lost 19 of E1_PH_A's 21 phase-field
    vias that way (22 -> 21 opens, esc_current B-F stitch FAIL). Those nets are not tried."""
    txt = open(os.path.join(d, "BC46.kicad_pcb")).read()
    nl = json.load(open(os.path.join(G, "cad", "netlist.json")))       # builder copper: fields and pours (not locked)
    power = {f[0] for f in nl.get("via_fields", [])} | {z[1] for z in nl.get("power_zones", [])}
    return power | {m.group(2) for m in re.finditer(r'\((?:via|segment|arc)\b((?:(?!\n\t\().)*?)\(locked yes\)(?:(?!\n\t\().)*?\(net "([^"]*)"\)', txt, re.S)}


cnt = lambda d: collections.Counter(v["type"] for v in d["violations"])
cur = drc(best)
LOCKED = locked_nets(best)
start_n, log = len(cur["unconnected_items"]), []
print("start %s: %d unconnected, violations %s" % (START, start_n, dict(cnt(cur))), flush=True)
for p in range(PASSES):
    kept_any, tried = False, set()
    while True:
        todo = [n for n, _ in sorted(open_nets(cur).items(), key=lambda kv: (-kv[1], kv[0])) if n not in tried]
        for n in [n for n in todo if n in LOCKED]:
            tried.add(n)
            log.append({"pass": p + 1, "net": n, "kept": False, "skipped": "locked copper"})
            print("pass %d %-14s skipped: locked builder / template copper" % (p + 1, n), flush=True)
        todo = [n for n in todo if n not in LOCKED]
        if not todo:
            break
        net = todo[0]
        tried.add(net)
        t0 = time.time()
        env = dict(os.environ, SHOVE_SRC="hr", SHOVE_DST="hr_try", SHOVE_NETS=net, SHOVE_ALLOW_TARGET="1",
                   SHOVE_MAX_VICTIMS=os.environ.get("SHOVE_MAX_VICTIMS", "3"))
        for attempt in (1, 2):                  # a KiCad Python step can segfault at exit (Py_FinalizeEx):
            subprocess.run(["nice", "zsh", "tools/finish_shove.sh", ID, "0"], env=env, capture_output=True)
            if os.path.exists(os.path.join(tmp, "shove.json")):
                break                           # no verdict written: run the same try once more
        rec = {"pass": p + 1, "net": net, "before": len(cur["unconnected_items"])}
        try:
            r = json.load(open(os.path.join(tmp, "shove.json")))
        except (OSError, ValueError):
            r = {"accepted": False, "error": "no shove.json"}
        ok = r.get("accepted", False)
        if ok:
            subprocess.run(["nice", PY, "tools/dangling.py", os.path.join(tmp, "BC46.kicad_pcb")], capture_output=True)
            d = drc(tmp)
            ok = len(d["unconnected_items"]) < len(cur["unconnected_items"]) and not (cnt(d) - cnt(cur))
            rec["after"] = len(d["unconnected_items"])
        else:
            rec["after"] = r.get("unconnected_after")
        rec.update(kept=ok, s=round(time.time() - t0))
        log.append(rec)
        print("pass %d %-14s %s -> %s  %s  (%d s)" % (p + 1, net, rec["before"], rec["after"],
                                                    "KEPT" if ok else "rejected", rec["s"]), flush=True)
        if ok:
            shutil.rmtree(best)
            shutil.copytree(tmp, best)
            cur, kept_any = d, True
        json.dump({"start": START, "start_unconnected": start_n, "now_unconnected": len(cur["unconnected_items"]),
                   "violations": dict(cnt(cur)), "tries": log}, open(os.path.join(best, "handroute.json"), "w"), indent=1)
    if not kept_any:
        break
shutil.rmtree(tmp, ignore_errors=True)
print("handroute %s: %d -> %d unconnected, %d of %d tries kept, violations %s" % (
    ID, start_n, len(cur["unconnected_items"]), sum(r["kept"] for r in log), len(log), dict(cnt(cur))), flush=True)
