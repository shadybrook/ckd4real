"""Route only chosen nets of a placed board, with the shared router at another power width (gens/fc40, 23 Dec 2026).
    python3 gens/fc40/wide.py <gen id> <start dir> <out dir> <NET,NET,...> [--w 0.5] [--secs 20] [--seed 1] [--lock]
tools/nego.c is compiled from a copy whose power class (kind 2) is --w mm wide instead of 0.30; clearances and every
other rule are untouched. Only the listed nets are opened to it (the DRC list is filtered); --free nets stay fixed."""
import argparse, json, os, re, shutil, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument("id"); ap.add_argument("start"); ap.add_argument("out"); ap.add_argument("nets")
ap.add_argument("--w", type=float, default=.5); ap.add_argument("--secs", type=int, default=20); ap.add_argument("--seed", type=int, default=1); ap.add_argument("--free", default=""); ap.add_argument("--avoid", default="", help="x1,y1,x2,y2[,layer index];... no-track boxes for these nets")
a = ap.parse_args(); os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
PY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"), "tools/kpy.py"]
G = "gens/" + a.id; S = G + "/" + a.start; D = G + "/" + a.out; T = G + "/.wide"; os.makedirs(T, exist_ok=True)
def run(c):
    r = subprocess.run(c, capture_output=True, text=True)
    if r.returncode: sys.exit("failed %s\n%s" % (c, (r.stdout + r.stderr)[-1500:]))
    return r.stdout
run(["sh", "tools/drc.sh", S + "/BC46.kicad_pcb", T + "/drc.json"]); d = json.load(open(T + "/drc.json")); want = set(a.nets.split(","))
net = lambda u: re.search(r"\[([^\]]+)\]", u["items"][0]["description"]).group(1)
d["unconnected_items"] = [u for u in d["unconnected_items"] if net(u) in want]; json.dump(d, open(T + "/drc.json", "w"))
print("opens on the listed nets:", len(d["unconnected_items"]))
print(run(PY + ["tools/nego_extract.py", S + "/BC46.kicad_pcb", T + "/drc.json", G + "/cad/netlist.json", T + "/in.txt", a.free]).split("extracted")[-1].strip())
if a.avoid:
    lay = open(T + "/in.txt").readline().split()[1:]
    with open(T + "/in.txt", "a") as f:
        for q in a.avoid.split(";"):
            v = [float(x) for x in q.split(",")]
            for l in ([int(v[4])] if len(v) > 4 else range(len(lay))):
                f.write("P 65001 %d 2 -1 4 %g %g %g %g %g %g %g %g\n" % (l, v[0], v[1], v[2], v[1], v[2], v[3], v[0], v[3]))
c = open("tools/nego.c").read(); w0 = "{0.30, 0.30}}, CL"; assert w0 in c
open(T + "/nego_w.c", "w").write(c.replace(w0, "{%.2f, %.2f}}, CL" % (a.w, a.w)))
h = open(T + "/in.txt"); L = h.readline().split(); B = h.readline().split()
subprocess.run(["clang", "-O3", "-march=native", "-ffast-math", "-w", "-DNL=%d" % (len(L) - 1), "-DBW=%s" % B[1], "-o", T + "/nego", T + "/nego_w.c", "-lm"], check=True)
o = run(["nice", T + "/nego", T + "/in.txt", T + "/o", str(a.secs), str(a.seed), "40", ".6"]); print("\n".join(o.splitlines()[-6:]))
if os.path.abspath(S) != os.path.abspath(D):
    shutil.rmtree(D, ignore_errors=True); shutil.copytree(S, D)
print(run(PY + ["tools/nego_apply.py", S + "/BC46.kicad_pcb", T + "/in.txt", T + "/o", D + "/BC46.kicad_pcb"]).strip().splitlines()[-1])
print(run(["sh", "tools/drc.sh", D + "/BC46.kicad_pcb", D + "/drc.json"]).strip())
