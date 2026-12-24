"""Try every quick fix tools/quickfix.py finds, one at a time, on a copy of a finished board; keep a fix only if KiCad
DRC shows fewer unconnected items and no violation that was not there before.
    python3 tools/quickfix_run.py <gen id> [src dir, default fin] [dst dir, default fin3]
gens/<id>/<dst>/ ends as the best board; <dst>/quickfix.json records every attempt. The source dir is not changed.
"""
import json, os, shutil, subprocess, sys

ID = sys.argv[1]
SRC = sys.argv[2] if len(sys.argv) > 2 else "fin"
DST = sys.argv[3] if len(sys.argv) > 3 else "fin3"
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
G = os.path.join("gens", ID)
PY = os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3")
dst, tmp = os.path.join(G, DST), os.path.join(G, DST + "_try")
for d in (dst, tmp):
    shutil.rmtree(d, ignore_errors=True)
shutil.copytree(os.path.join(G, SRC), dst)
shutil.copytree(os.path.join(G, SRC), tmp)

def drc(board, out):
    subprocess.run(["sh", "tools/drc.sh", board, out], capture_output=True)
    return json.load(open(out))

key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
best = drc(os.path.join(dst, "BC46.kicad_pcb"), os.path.join(dst, "drc.json"))
start_open = len(best["unconnected_items"])
log, tried = [], set()
while True:
    plan = os.path.join(tmp, "plan.json")
    subprocess.run(["nice", PY, "tools/quickfix.py", "plan", os.path.join(dst, "BC46.kicad_pcb"),
                    os.path.join(dst, "drc.json"), plan], capture_output=True)
    todo = [o for o in json.load(open(plan)) if json.dumps(o["open"][:5]) not in tried]
    if not todo:
        break
    o = todo[0]
    tried.add(json.dumps(o["open"][:5]))
    json.dump(o["cands"], open(os.path.join(tmp, "cands.json"), "w"))
    rec = {"net": o["open"][0], "from": o["open"][5], "to": o["open"][6], "attempts": []}
    for i, c in enumerate(o["cands"]):
        shutil.copy(os.path.join(dst, "BC46.kicad_pcb"), os.path.join(tmp, "BC46.kicad_pcb"))
        r = subprocess.run(["nice", PY, "tools/quickfix.py", "apply", os.path.join(tmp, "BC46.kicad_pcb"),
                            os.path.join(tmp, "cands.json"), str(i)], capture_output=True, text=True)
        if r.returncode:
            rec["attempts"].append({"cand": i, "kind": c["kind"], "error": r.stderr[-400:]})
            continue
        d = drc(os.path.join(tmp, "BC46.kicad_pcb"), os.path.join(tmp, "drc.json"))
        new = sorted({key(v) for v in d["violations"]} - {key(v) for v in best["violations"]})
        ok = len(d["unconnected_items"]) < len(best["unconnected_items"]) and not new
        rec["attempts"].append({"cand": i, "kind": c["kind"], "layers": [s[2] for s in c["segs"]], "vias": c["nvias"],
                                "unconnected": [len(best["unconnected_items"]), len(d["unconnected_items"])],
                                "new_violations": [n[0] for n in new], "accepted": ok})
        print("%-12s cand %d %-8s %s vias %d: unconnected %d -> %d, new %s -> %s" % (
            rec["net"], i, c["kind"], "/".join(s[2] for s in c["segs"]), c["nvias"], len(best["unconnected_items"]),
            len(d["unconnected_items"]), [n[0] for n in new] or "none", "ACCEPT" if ok else "reject"), flush=True)
        if ok:
            shutil.copy(os.path.join(tmp, "BC46.kicad_pcb"), os.path.join(dst, "BC46.kicad_pcb"))
            shutil.copy(os.path.join(tmp, "drc.json"), os.path.join(dst, "drc.json"))
            best = d
            break
    log.append(rec)
summary = {"source": SRC, "unconnected_before": start_open, "unconnected_after": len(best["unconnected_items"]),
           "violations_after": len(best["violations"]), "fixes_accepted": sum(any(a.get("accepted") for a in r["attempts"]) for r in log),
           "opens_tried": len(log), "log": log}
json.dump(summary, open(os.path.join(dst, "quickfix.json"), "w"), indent=1)
shutil.rmtree(tmp, ignore_errors=True)
print("quickfix %s: %d -> %d unconnected, %d fixes kept of %d tried, %d DRC violations" % (
    ID, start_open, summary["unconnected_after"], summary["fixes_accepted"], len(log), summary["violations_after"]))
