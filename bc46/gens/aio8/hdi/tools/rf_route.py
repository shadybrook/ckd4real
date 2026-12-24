"""RF feeds as 50 ohm grounded coplanar waveguide (21 Dec 2026, study/FAB_FACTS.md "RF feeds are not 50 ohm").
    python3 tools/rf_route.py <gen id> <start dir> [--nets A,B] [--width 0.20] [--gap 0.20] [--passes 6]
Industry order: critical nets first. Here they come after the autorouter, so their copper is cleared and routed again
with everything else fixed:
  1. a copy of <start> goes to gens/<id>/rf/; the nets' tracks and vias are deleted;
  2. KiCad netclass RF_50 (width, clearance = gap, so the F.Cu GND pour keeps the gap) on those nets in the .kicad_pro;
  3. DSN: the nets move to class RF_50, (use_layer F.Cu) and no via: one layer, no layer change, over In1.Cu GND;
  4. Freerouting (every other wire protected), merge, dangling clean-up, DRC.
Kept (rf/rf_route.json "accepted") only if every RF net is connected, total unconnected did not go up, and no
violation type grew. Width and gap: JLC impedance calculator points for L1 over L2 (study/FAB_FACTS.md).
"""
import argparse, collections, json, os, re, shutil, subprocess, time

ap = argparse.ArgumentParser()
ap.add_argument("id"); ap.add_argument("start")
ap.add_argument("--nets", default=""); ap.add_argument("--width", type=float, default=0.20)
ap.add_argument("--gap", type=float, default=0.20); ap.add_argument("--passes", type=int, default=6)
ap.add_argument("--free", type=float, default=0.0)   # mm round the RF pads: router copper there (GND and signal
# nets, never builder copper, power / via-field / locked nets or HSE) becomes movable for Freerouting
a = ap.parse_args()
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
G = os.path.join("gens", a.id)
W = os.path.join(G, "rf")
KPY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"),
       os.path.abspath("tools/kpy.py")]
FR = os.path.expanduser("~/100xDevs/flight-computer/tools/freerouting-2.6.0/freerouting-cli")
SLOTS = os.path.join("gens", ".frslots")
ENV = dict(os.environ, KICAD_FPLIB=os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints"))
src = open(os.path.join(G, "gen", "bc46.py")).read()
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", src, re.M).group(1)))
NETS = set(filter(None, a.nets.split(","))) or RF


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, env=ENV, **kw)


def drc(d):
    run(["sh", "tools/drc.sh", os.path.join(d, "BC46.kicad_pcb"), os.path.join(d, "drc.json")])
    return json.load(open(os.path.join(d, "drc.json")))


cnt = lambda d: collections.Counter(v["type"] for v in d["violations"])
net_of = lambda u: (re.search(r"\[([^\]]+)\]", u["items"][0]["description"]) or [None, None])[1]

shutil.rmtree(W, ignore_errors=True)
shutil.copytree(os.path.join(G, a.start), W)
for f in ("board.ses", "board.dsn", "rf_route.json", "ripup.json"):
    if os.path.exists(os.path.join(W, f)):
        os.remove(os.path.join(W, f))
before = drc(W)

# 1 + drop the outer GND pours (pours_after; merge pours them again)
r = run(KPY + ["-", W, ",".join(sorted(NETS))], input=r'''
import json, os, sys, pcbnew
out, nets = sys.argv[1], set(sys.argv[2].split(","))
nl = json.load(open(os.path.join(out, "netlist.json")))
b = pcbnew.LoadBoard(os.path.join(out, "BC46.kicad_pcb"))
gone = [t for t in b.GetTracks() if t.GetNetname() in nets and not t.IsLocked()]
for t in gone:
    b.Remove(t)
drop = [z for z in b.Zones() if not z.GetIsRuleArea() and z.GetAssignedPriority() == 1
        and nl.get("pours_after", {}).get(b.GetLayerName(z.GetLayer())) == z.GetNetname()]
for z in drop:
    b.Remove(z)
b.Save(os.path.join(out, "BC46.kicad_pcb"))
print("removed %d RF tracks/vias, dropped %d pours" % (len(gone), len(drop)))
''')
print(r.stdout.strip() or r.stderr[-400:], flush=True)

# 2: KiCad netclass RF_50
pro = os.path.join(W, "BC46.kicad_pro")
d = json.load(open(pro))
ns = d["net_settings"]
base = next(c for c in ns["classes"] if c["name"] == "Default")
rf = dict(base, name="RF_50", track_width=a.width)   # clearance: the Default class's; the gap to the pour below
dru = os.path.join(W, "BC46.kicad_dru")
open(dru, "a").write("\n# RF_50 grounded coplanar gap to the GND pour (tools/rf_route.py)\n(rule rf_50_gap (condition \"A.NetClass == 'RF_50' && B.Type == 'Zone'\")\n  (constraint clearance (min %.2fmm)))\n" % a.gap)
ns["classes"] = [c for c in ns["classes"] if c["name"] != "RF_50"] + [rf]
ns["netclass_patterns"] = [p for p in ns.get("netclass_patterns", []) if p.get("netclass") != "RF_50"] + \
                          [{"netclass": "RF_50", "pattern": n} for n in sorted(NETS)]
json.dump(d, open(pro, "w"), indent=2)
nlp = os.path.join(W, "netlist.json")              # the merge reads its widths from here when it has them
r = run(["nice"] + KPY + [os.path.join(G, "gen", "pcb_build.py"), "dsn", W, "BC46"])
dsn = os.path.join(W, "board.dsn")
if not os.path.exists(dsn):
    raise SystemExit("dsn failed: " + r.stdout[-400:] + r.stderr[-400:])

# 3: DSN class RF_50 on F.Cu only, no via
s = open(dsn).read()
qn = lambda n: '"%s"' % n if re.search(r'[\s()"]', n) else n
for n in NETS:
    s = re.sub(r"(\(class \S+(?:\s+[^()\s]+)*?)\s+%s(?=[\s)])" % re.escape(qn(n)), r"\1", s, count=1)
cls = "    (class RF_50 %s\n      (circuit\n        (use_layer F.Cu)\n      )\n      (rule\n        (width %d)\n        (clearance %d)\n      )\n    )\n" % (
    " ".join(qn(n) for n in sorted(NETS)), round(a.width * 1000), round(a.gap * 1000))
i = s.index("    (class ")
s = s[:i] + cls + s[i:]
if a.free > 0:
    pads = json.loads(run(KPY + ["-", os.path.join(G, a.start, "BC46.kicad_pcb"), ",".join(sorted(NETS))], input=r'''
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); nets = set(sys.argv[2].split(","))
print(json.dumps([[p.GetPosition().x / 1000.0, -p.GetPosition().y / 1000.0] for f in b.GetFootprints() for p in f.Pads() if p.GetNetname() in nets]))
''').stdout.strip().splitlines()[-1])
    nl = json.load(open(os.path.join(G, "cad", "netlist.json")))
    keep = {f[0] for f in nl.get("via_fields", [])} | {z[1] for z in nl.get("power_zones", [])} | set(nl.get("power_nets", [])) | {"HSE_IN", "HSE_OUT"}
    keep -= {"GND"}
    m = a.free * 1000
    near = lambda x, y: any(abs(x - px) <= m and abs(y - py) <= m for px, py in pads)
    placed = os.path.join(G, "fr", "placed.kicad_pcb")
    bv = json.loads(run(KPY + ["-", placed], input=r'''
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
print(json.dumps([[t.GetNetname(), t.GetPosition().x / 1000.0, -t.GetPosition().y / 1000.0] for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]))
''').stdout.strip().splitlines()[-1])
    bvs = {(n, round(x / 2), round(y / 2)) for n, x, y in bv}
    w = s.index("(wiring"); head, wiring = s[:w], s[w:]
    freed = [0]
    def wire(mm):
        layer, pts, net = mm.group(1), [float(v) for v in mm.group(2).split()], mm.group(3).strip('"')
        xy = list(zip(pts[1::2], pts[2::2]))
        if net in keep or not any(near(x, y) for x, y in xy):
            return mm.group(0)
        freed[0] += 1
        return mm.group(0).replace("(type protect)", "(type route)")
    def via(mm):
        x, y, net = float(mm.group(1)), float(mm.group(2)), mm.group(3).strip('"')
        if net in keep or not near(x, y) or any((net, round(x / 2) + i, round(y / 2) + j) in bvs for i in (-1, 0, 1) for j in (-1, 0, 1)):
            return mm.group(0)
        freed[0] += 1
        return mm.group(0).replace("(type protect)", "(type route)")
    wiring = re.sub(r"\(wire \(path (\S+) ([-\d.\s]+)\)\(net ([^)]+)\)\(type protect\)\)", wire, wiring)
    wiring = re.sub(r'\(via "[^"]+"\s+([-\d.]+) ([-\d.]+) \(net ([^)]+)\)\(type protect\)\)', via, wiring)
    s = head + wiring
    print("freed %d router wires/vias within %.1f mm of the RF pads" % (freed[0], a.free), flush=True)
open(dsn, "w").write(s)

# 4: Freerouting in this fork's slot
os.makedirs(SLOTS, exist_ok=True)
while True:
    try:
        os.mkdir(os.path.join(SLOTS, "1")); open(os.path.join(SLOTS, "1", "owner"), "w").write(a.id + "-rf"); break
    except FileExistsError:
        time.sleep(20)
try:
    run(["nice", "-n", "10", FR, "-de", dsn, "-do", os.path.join(W, "board.ses"), "-mp", str(a.passes), "-mt", "4",
         "--router.automatic_neckdown=false", "--router.optimizer.enabled=false", "--router.fanout.enabled=false"],
        timeout=2400)
finally:
    shutil.rmtree(os.path.join(SLOTS, "1"), ignore_errors=True)
if not os.path.exists(os.path.join(W, "board.ses")):
    raise SystemExit("no session written")
r = run(["nice"] + KPY + ["gen/pcb_build.py", "merge", W, "BC46"])
run(KPY + ["tools/dangling.py", os.path.join(W, "BC46.kicad_pcb")])
after = drc(W)
rf_open = sorted({net_of(u) for u in after["unconnected_items"]} & NETS)
res = {"nets": sorted(NETS), "width": a.width, "gap": a.gap, "free_mm": a.free,
       "unconnected_before": len(before["unconnected_items"]), "unconnected_after": len(after["unconnected_items"]),
       "rf_nets_open": rf_open, "more_violations_by_type": dict(cnt(after) - cnt(before))}
res["accepted"] = not rf_open and res["unconnected_after"] <= res["unconnected_before"] and not res["more_violations_by_type"]
json.dump(res, open(os.path.join(W, "rf_route.json"), "w"), indent=1)
print(json.dumps(res), flush=True)
