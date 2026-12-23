"""FC VTX RF chain routed first (fc8, 21 Dec 2026; study/FAB_FACTS.md "RF feeds are not 50 ohm"). The industry order:
the RF path is laid out by hand before anything else and kept fixed, as tools/esc_template.py does for the ESC
power stages.
    <kicad python> tools/kpy.py tools/rf_template.py <gen dir>     (after pcb_build place + extract, before dsn)
- Nets: VTX_PAOUT (RTC6705 pins 34 / 35 -> DC block C59 and feed inductor L2), VTX_ATT_IN, VTX_ATT_OUT (the pi
  attenuator C59 -> R41 -> C60 with shunts R40 / R42), PA_IN (C60 -> SE5004L pin 3), PA_OUT (pin 13 -> FL1),
  VTX_ANT (FL1 -> U.FL J2). Pads are found by net on the named part, so a moved part moves its route.
- Tracks: F.Cu only, 0.20 mm (50 ohm grounded coplanar over In1.Cu GND, JLC calculator points), 45-degree corners,
  no via. Then a GND via fence (0.35 / 0.20 board via) 0.55 mm from the centre line of the 5.8 GHz lines, every
  0.8 mm (lambda/20 = 1.5 mm), wherever it fits.
- Everything added is locked (the DSN export makes it protected wiring; handroute / ripup skip locked nets).
- KiCad DRC then names any violation the placed board did not have; fence vias in one are removed and DRC runs
  again. A template TRACK in a violation stops the build (the board is not saved): the placement must change.
  tpl/rf_template.json records the result.
"""
import collections, json, math, os, subprocess, sys
import pcbnew

GEN = os.path.abspath(sys.argv[1])
CAD = os.path.join(GEN, "cad")
PCB = os.path.join(CAD, "BC46.kicad_pcb")
MM, T = pcbnew.FromMM, (lambda v: v / 1e6)
W = 0.20
CLI = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")
b = pcbnew.LoadBoard(PCB)


def pad(ref, net):
    f = b.FindFootprintByReference(ref)
    ps = [p for p in f.Pads() if p.GetNetname() == net]
    if not ps:
        raise SystemExit("rf_template: %s has no %s pad" % (ref, net))
    return ps


def xy(p):
    q = p.GetPosition()
    return (T(q.x), T(q.y))


segs = collections.defaultdict(list)          # net -> [(x1, y1, x2, y2)]


def line(net, *pts):
    for a, c in zip(pts, pts[1:]):
        if math.hypot(c[0] - a[0], c[1] - a[1]) > 1e-4:
            segs[net].append((a[0], a[1], c[0], c[1]))


def l45(net, a, c, first="h"):
    """a -> c: straight, or one 45-degree corner (horizontal / vertical leg first)."""
    dx, dy = c[0] - a[0], c[1] - a[1]
    if abs(dx) < 1e-3 or abs(dy) < 1e-3 or abs(abs(dx) - abs(dy)) < 1e-3:
        line(net, a, c)
        return
    d = min(abs(dx), abs(dy))
    sx, sy = math.copysign(1, dx), math.copysign(1, dy)
    if abs(dx) > abs(dy):
        m = (c[0] - sx * d, a[1]) if first == "h" else (a[0] + sx * d, c[1])
    else:
        m = (a[0], c[1] - sy * d) if first == "h" else (c[0], a[1] + sy * d)
    line(net, a, m, c)


# VTX_PAOUT: tie RTC6705 pins 34 / 35 near their outer end, then to L2 and (45 degrees) to C59
pins = sorted((xy(p) for p in pad("U14", "VTX_PAOUT")), key=lambda q: q[0])
p34, p35 = pins[0], pins[-1]
ytie = p34[1] + 0.25
line("VTX_PAOUT", (p34[0], ytie), (p35[0], ytie))
l2a, c59a = xy(pad("L2", "VTX_PAOUT")[0]), xy(pad("C59", "VTX_PAOUT")[0])
line("VTX_PAOUT", (p35[0], ytie), l2a)
ydrop = ytie + 0.45                           # straight down past the pin row first (U14 pin 33 GND beside it)
dd = c59a[1] - ydrop
line("VTX_PAOUT", (p34[0], ytie), (p34[0], ydrop), (p34[0] - dd, c59a[1]), c59a)
# attenuator: column hops and the shunt stubs
c59b, r41a = xy(pad("C59", "VTX_ATT_IN")[0]), xy(pad("R41", "VTX_ATT_IN")[0])
r40a = xy(pad("R40", "VTX_ATT_IN")[0])
line("VTX_ATT_IN", c59b, r41a)
line("VTX_ATT_IN", (c59b[0], r40a[1]), r40a)
r41b, c60a, r42a = xy(pad("R41", "VTX_ATT_OUT")[0]), xy(pad("C60", "VTX_ATT_OUT")[0]), xy(pad("R42", "VTX_ATT_OUT")[0])
line("VTX_ATT_OUT", r41b, c60a)
line("VTX_ATT_OUT", (r41b[0], r42a[1]), r42a)
# PA_IN: C60 down, 45 degrees into U15 pin 3 (horizontal last, between pins 2 and 4)
c60b, u3 = xy(pad("C60", "PA_IN")[0]), xy(pad("U15", "PA_IN")[0])
d = min(0.5, abs(u3[1] - c60b[1]))
line("PA_IN", c60b, (c60b[0], u3[1] - d), (c60b[0] + d, u3[1]), u3)
# PA_OUT: U15 pin 13 east, 45 degrees down, into FL1 pad 1 from above
u13, f1 = xy(pad("U15", "PA_OUT")[0]), xy(pad("FL1", "PA_OUT")[0])
d = min(0.4, f1[1] - u13[1])
line("PA_OUT", u13, (f1[0] - d, u13[1]), (f1[0], u13[1] + d), f1)
# VTX_ANT: FL1 pad 3 straight down to the U.FL signal pad
f3, j2 = xy(pad("FL1", "VTX_ANT")[0]), xy(pad("J2", "VTX_ANT")[0])
l45("VTX_ANT", f3, j2, "v")

# The template owns its corridor: builder fan-out (escape stubs and vias placed by pcb_build) of other nets that
# comes within reach of a template line is removed and recorded; those pads are then joined by the F.Cu GND pour,
# the fence or the router, like any other pad.
def seg_dist(px, py, s):
    x1, y1, x2, y2 = s
    L2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = 0 if L2 == 0 else max(0, min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / L2))
    return math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)))


allsegs = [(n, s_) for n, ss in segs.items() for s_ in ss]
REACH_VIA = W / 2 + 0.25 + 0.10 + 0.01        # via hole (0.20) to template copper 0.25 + its ring
REACH_TRK = W / 2 + 0.10 + 0.01               # track edge to template copper: 0.10 + half its width (added below)
cleared = []
vias_gone = []
doomed = []                                   # removed after both scans (removing mid-scan breaks the SWIG deque)
tracks0 = list(b.GetTracks())
for t in tracks0:
    if t.GetClass() != "PCB_VIA" or t.IsLocked():
        continue
    x, y = T(t.GetPosition().x), T(t.GetPosition().y)
    if any(t.GetNetname() != n and seg_dist(x, y, s_) < REACH_VIA + T(t.GetDrill()) / 2 for n, s_ in allsegs):
        vias_gone.append((x, y)); cleared.append("via %s (%.2f, %.2f)" % (t.GetNetname(), x, y)); doomed.append(t)
for t in tracks0:
    if t.GetClass() == "PCB_VIA" or t.IsLocked() or t.GetLayer() != pcbnew.F_Cu and not any(
            math.hypot(T(e.x) - vx, T(e.y) - vy) < 0.01 for e in (t.GetStart(), t.GetEnd()) for vx, vy in vias_gone):
        continue
    a_, e_ = t.GetStart(), t.GetEnd()
    pts = [(T(a_.x) + (T(e_.x) - T(a_.x)) * k / 10, T(a_.y) + (T(e_.y) - T(a_.y)) * k / 10) for k in range(11)]
    hit = any(t.GetNetname() != n and seg_dist(px, py, s_) < REACH_TRK + T(t.GetWidth()) / 2 for n, s_ in allsegs for px, py in pts)
    stub = any(math.hypot(T(e.x) - vx, T(e.y) - vy) < 0.01 for e in (a_, e_) for vx, vy in vias_gone)
    if hit or stub:
        cleared.append("track %s %s (%.2f, %.2f)-(%.2f, %.2f)" % (t.GetNetname(), b.GetLayerName(t.GetLayer()), T(a_.x), T(a_.y), T(e_.x), T(e_.y)))
        doomed.append(t)
for t in doomed:
    b.Remove(t)

added = []
for net, ss in segs.items():
    ni = b.FindNet(net)
    for x1, y1, x2, y2 in ss:
        t = pcbnew.PCB_TRACK(b)
        t.SetStart(pcbnew.VECTOR2I(MM(x1), MM(y1))); t.SetEnd(pcbnew.VECTOR2I(MM(x2), MM(y2)))
        t.SetWidth(MM(W)); t.SetLayer(pcbnew.F_Cu); t.SetNet(ni); t.SetLocked(True)
        b.Add(t); added.append(t)
# GND fence along the 5.8 GHz lines
gnd = b.FindNet("GND")
fence = []
# A fence via may not sit in any pad (KiCad hands a via on a pad that pad's net) nor within hole / copper reach of
# non-GND copper: 0.10 hole radius + 0.25 hole clearance from the via centre to a pad's box, 0.45 to another via.
_obst = []                                     # (x0, y0, x1, y1, net)
for f in b.GetFootprints():
    for pd in f.Pads():
        bb = pd.GetBoundingBox()
        _obst.append((T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom()), pd.GetNetname()))
_ovias = [(T(t.GetPosition().x), T(t.GetPosition().y)) for t in b.GetTracks() if t.GetClass() == "PCB_VIA" and t.GetNetname() != "GND"]


def fence_ok(x, y):
    for x0, y0, x1, y1, n in _obst:
        dx, dy = max(x0 - x, 0, x - x1), max(y0 - y, 0, y - y1)
        dd = math.hypot(dx, dy)
        if dd < 0.18 or (n != "GND" and dd < 0.36):
            return False
    if any(math.hypot(vx - x, vy - y) < 0.45 for vx, vy in _ovias):
        return False
    if any(math.hypot(T(v.GetPosition().x) - x, T(v.GetPosition().y) - y) < 0.55 for v in fence):
        return False
    return not any(seg_dist(x, y, s_) < W / 2 + 0.36 for n, s_ in allsegs)
for net in ("VTX_PAOUT", "PA_IN", "PA_OUT", "VTX_ANT"):
    for x1, y1, x2, y2 in segs[net]:
        L = math.hypot(x2 - x1, y2 - y1)
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        for k in range(int(L / 0.8) + 1):
            s_ = min(L, 0.4 + k * 0.8)
            for side in (1, -1):
                x, y = x1 + ux * s_ - side * uy * 0.55, y1 + uy * s_ + side * ux * 0.55
                if not fence_ok(x, y):
                    continue
                v = pcbnew.PCB_VIA(b)
                v.SetPosition(pcbnew.VECTOR2I(MM(x), MM(y))); v.SetWidth(MM(0.35)); v.SetDrill(MM(0.20))
                v.SetNet(gnd); v.SetLocked(True)
                b.Add(v); fence.append(v)
tmp = PCB + ".rf_tmp.kicad_pcb"


def drc(path):
    out = path + ".drc.json"
    subprocess.run([CLI, "pcb", "drc", "--format", "json", "--all-track-errors", "--severity-error", "--refill-zones", "-o", out, path],
                   capture_output=True)
    return json.load(open(out))


base = drc(PCB)
key = lambda v: (v["type"], tuple(sorted(i["uuid"] for i in v["items"])))
before = {key(v) for v in base["violations"]}
track_ids = {t.m_Uuid.AsString() for t in added}
fence_why = collections.Counter()
for k in range(6):
    b.Save(tmp)
    d = drc(tmp)
    new = [v for v in d["violations"] if key(v) not in before]
    ids = {i["uuid"] for v in new for i in v["items"]}
    fids = {v.m_Uuid.AsString() for v in fence}
    for v in new:
        if {i["uuid"] for i in v["items"]} & fids:
            fence_why[v["type"] + ": " + " / ".join(i["description"][:40] for i in v["items"])] += 1
    gone = [v for v in fence if v.m_Uuid.AsString() in ids]
    if not gone:
        break
    for v in gone:
        b.Remove(v); fence.remove(v)
bad_tracks = {i["uuid"] for v in new for i in v["items"]} & track_ids     # after the fence is cleaned up
for f in (tmp, tmp + ".drc.json", PCB + ".drc.json"):
    if os.path.exists(f):
        os.remove(f)
os.makedirs(os.path.join(GEN, "tpl"), exist_ok=True)
lengths = {n: round(sum(math.hypot(s[2] - s[0], s[3] - s[1]) for s in ss), 2) for n, ss in segs.items()}
rec = {"nets": lengths, "width": W, "tracks": len(added), "fence_vias": len(fence), "builder_fanout_cleared": cleared, "fence_removed_for": dict(fence_why.most_common(12)),
       "track_violations": [dict(type=v["type"], desc=v["description"], items=[i["description"] for i in v["items"]])
                            for v in new if {i["uuid"] for i in v["items"]} & track_ids]}
json.dump(rec, open(os.path.join(GEN, "tpl", "rf_template.json"), "w"), indent=1)
print(json.dumps(rec))
sys.stdout.flush()
if bad_tracks:
    print("rf_template: %d template tracks in new DRC violations: board NOT saved; change the placement" % len(bad_tracks))
    sys.stdout.flush(); os._exit(1)
b.Save(PCB)
chk = pcbnew.LoadBoard(PCB)
fpos = {(round(T(v.GetPosition().x), 3), round(T(v.GetPosition().y), 3)) for v in fence}
wrong = [t.GetNetname() for t in chk.GetTracks() if t.GetClass() == "PCB_VIA"
         and (round(T(t.GetPosition().x), 3), round(T(t.GetPosition().y), 3)) in fpos and t.GetNetname() != "GND"]
if wrong:
    print("rf_template: %d fence vias not GND after the save (%s): stop" % (len(wrong), sorted(set(wrong))))
    sys.stdout.flush(); os._exit(1)
print("rf_template: %d tracks, %d fence vias, locked; saved" % (len(added), len(fence)))
sys.stdout.flush(); os._exit(0)
