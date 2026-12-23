"""Straighten detours on a finished board: rip the worst detour nets, route them again, keep the result only if it is better. 23 Dec 2026.
    python3 tools/nego_tidy.py <gen id> <start dir> <out dir> [--iters 6] [--n 3] [--secs 12] [--free NETS] [--old side]
Detour = routed length - 1.2 x the net's minimum spanning tree over its pads (KiCad pad centres). Kept: 0 opens, 0 DRC
violations and less total detour. A net that did not improve is not tried again. Locked copper, power, planes, RF, HSE stay."""
import argparse, json, os, shutil, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument("id"); ap.add_argument("start"); ap.add_argument("out")
ap.add_argument("--iters", type=int, default=6); ap.add_argument("--n", type=int, default=3); ap.add_argument("--secs", type=int, default=12); ap.add_argument("--free", default=""); a = ap.parse_args()
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"), "tools/kpy.py"]
G = "gens/%s/" % a.id; NL = json.load(open(G + "cad/netlist.json"))
CODE = r'''
import sys, json, math, collections, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); P = collections.defaultdict(list); L = collections.Counter(); LK = set()
for p in b.GetPads(): P[p.GetNetname()].append((p.GetPosition().x / 1e6, p.GetPosition().y / 1e6))
for t in b.GetTracks():
    if t.GetClass() != "PCB_VIA": L[t.GetNetname()] += t.GetLength() / 1e6
    else: L[t.GetNetname()] += 0.5
    if t.IsLocked(): LK.add(t.GetNetname())
r = {}
for n, q in P.items():
    if n in LK or len(q) < 2: continue
    d = [1e9] * len(q); d[0] = 0; left = set(range(len(q))); m = 0
    while left:
        i = min(left, key=lambda k: d[k]); left.discard(i); m += d[i]
        for k in left: d[k] = min(d[k], math.hypot(q[i][0] - q[k][0], q[i][1] - q[k][1]))
    r[n] = [round(L[n], 2), round(m, 2)]
print("JSON" + json.dumps(r))'''
def stat(d):
    o = subprocess.run(PY + ["-", d + "/BC46.kicad_pcb"], input=CODE, capture_output=True, text=True).stdout
    return json.loads(o[o.index("JSON") + 4:].splitlines()[0])
fix = set(NL["power_nets"]) | set(NL.get("rail_nets", [])) | set(NL["plane_nets"].values()) | {"HSE_IN", "HSE_OUT"}
det = lambda s: {n: l - 1.2 * m for n, (l, m) in s.items() if n not in fix and l > 0}
cur = G + a.start; out = G + a.out
if os.path.abspath(cur) != os.path.abspath(out): shutil.rmtree(out, ignore_errors=True); shutil.copytree(cur, out)
s = stat(out); D = det(s); tried = set(); tot = lambda D: sum(max(0, v) for v in D.values())
print("start: detour %.1f mm, signal length %.0f mm" % (tot(D), sum(l for n, (l, m) in s.items() if n not in fix)), flush=True)
for it in range(a.iters):
    w = [n for n in sorted(D, key=lambda n: -D[n]) if n not in tried and D[n] > 1.5][:a.n]
    if not w: break
    T = G + "td"; shutil.rmtree(T, ignore_errors=True); shutil.copytree(out, T); json.dump({"side": NL["board"]["size"][0], "strip": "none", "ripup": w}, open(T + "/tidy.json", "w"))
    subprocess.run(PY + ["tools/shrink_fc.py", out + "/BC46.kicad_pcb", G + "cad/netlist.json", T + "/tidy.json", T + "/BC46.kicad_pcb"], capture_output=True)
    o = subprocess.run([sys.executable, "tools/nego.py", a.id, "td", "--rounds", "5", "--secs", str(a.secs), "--jobs", "2", "--free", a.free, "--seed", str(11 + it)], capture_output=True, text=True).stdout
    d = json.load(open(G + "ng_best/drc.json")); N = det(stat(G + "ng_best")); ok = not d["violations"] and not d["unconnected_items"] and tot(N) < tot(D) - 0.3
    print("%d %s: opens %d, detour %.1f -> %.1f %s | %s" % (it + 1, ",".join(w), len(d["unconnected_items"]), tot(D), tot(N), "kept" if ok else "dropped", " ".join("%s %.1f->%.1f" % (n, D[n], N.get(n, 0)) for n in w)), flush=True)
    if ok:
        shutil.rmtree(out); shutil.copytree(G + "ng_best", out); better = {n for n in w if N[n] < D[n] - 1}; D = N; tried |= set(w) - better
    else: tried |= set(w)
shutil.rmtree(G + "td", ignore_errors=True)
print("end: detour %.1f mm" % tot(D))
