"""Close the last opens with the negotiated-congestion router (tools/nego.c). 22 Dec 2026.
    python3 tools/nego.py <gen id> <start dir> [--rounds 4] [--secs 40] [--jobs 3] [--free NETS] [--seed 1]
Each round: extract the best board, race <jobs> seeds / price settings in parallel, apply every result that is no
worse, KiCad DRC each. Kept: fewer unconnected and no violation type above the start's. An equal count with no new
violation becomes the next start (a different knot to untie) but only fewer opens replace gens/<id>/ng_best.
Then tools/dangling.py and DRC again. gens/<id>/ng_best/nego.json logs every round. The start dir is not changed.
"""
import argparse, collections, json, os, shutil, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument("id"); ap.add_argument("start")
ap.add_argument("--rounds", type=int, default=4); ap.add_argument("--secs", type=int, default=40); ap.add_argument("--jobs", type=int, default=3)
ap.add_argument("--free", default=""); ap.add_argument("--seed", type=int, default=1); a = ap.parse_args()
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"), "tools/kpy.py"]
G = "gens/" + a.id; W = G + "/ng"; BEST = G + "/ng_best"; NLJ = G + "/cad/netlist.json"
NEGO = G + "/ng/.nego"; built = False
CFG = [(40, .6), (15, 1.5), (100, 1), (25, .3), (60, 2), (8, 1)]


def run(c):
    r = subprocess.run(c, capture_output=True, text=True)
    if r.returncode:
        sys.exit("failed %s\n%s" % (c, (r.stdout + r.stderr)[-1500:]))
    return r.stdout


def drc(d):
    run(["sh", "tools/drc.sh", d + "/BC46.kicad_pcb", d + "/drc.json"]); j = json.load(open(d + "/drc.json"))
    return len(j["unconnected_items"]), collections.Counter(v["type"] for v in j["violations"])


def copy(s, d):
    shutil.rmtree(d, ignore_errors=True); shutil.copytree(s, d)


os.makedirs(W, exist_ok=True); cur = W + "/cur"; copy(G + "/" + a.start, cur); n0, v0 = drc(cur); n = best = n0; log = []
if os.path.abspath(G + "/" + a.start) != os.path.abspath(BEST):
    copy(cur, BEST)
print("start %s/%s: %d unconnected %s" % (a.id, a.start, n0, dict(v0)), flush=True)
for r in range(a.rounds):
    if not n:
        break
    run(PY + ["tools/nego_extract.py", cur + "/BC46.kicad_pcb", cur + "/drc.json", NLJ, W + "/in.txt", a.free])
    if not built:                        # one binary per run: signal layers and board side come from the board
        h = [open(W + "/in.txt")]; h = [h[0].readline().split(), h[0].readline().split()]; built = True
        subprocess.run(["clang", "-O3", "-march=native", "-ffast-math", "-w", "-DNL=%d" % (len(h[0]) - 1), "-DBW=%s" % h[1][1], "-o", NEGO, "tools/nego.c", "-lm"], check=True)
    ps = []
    for j in range(a.jobs):
        c = CFG[(r * a.jobs + j + a.seed) % len(CFG)]
        ps.append((c, subprocess.Popen(["nice", NEGO, W + "/in.txt", W + "/o%d" % j, str(a.secs), str(a.seed * 1000 + r * 10 + j), str(c[0]), str(c[1])], stdout=subprocess.PIPE, text=True)))
    res = []
    for j, (c, p) in enumerate(ps):
        o = p.communicate()[0]; last = o.strip().splitlines()[-1].split(); res.append((int(last[2]), int(last[6]), j, c))
    res.sort(); pick = None
    for op, ch, j, c in res[:2]:
        d = W + "/t%d" % j; copy(cur, d)
        run(PY + ["tools/nego_apply.py", cur + "/BC46.kicad_pcb", W + "/in.txt", W + "/o%d" % j, d + "/BC46.kicad_pcb"])
        run([PY[0], "tools/dangling.py", d + "/BC46.kicad_pcb"]); u, v = drc(d); bad = v - v0
        log.append(dict(round=r + 1, cfg=c, model=op, unconnected=u, new_violations=dict(bad)))
        if not bad and u <= n and (pick is None or u < pick[0]):
            pick = (u, d)
    msg = " ".join("%d(%d)%s" % (l["model"], l["unconnected"], l["new_violations"] or "") for l in log if l["round"] == r + 1)
    if pick:
        n = pick[0]; copy(pick[1], cur)
        if n < best:
            best = n; copy(cur, BEST)
    print("round %d model(KiCad): %s -> at %d, best %d" % (r + 1, msg, n, best), flush=True)
json.dump(dict(start=n0, best=best, rounds=log), open(BEST + "/nego.json", "w"), indent=1)
print("nego %s: %d -> %d unconnected" % (a.id, n0, best))
