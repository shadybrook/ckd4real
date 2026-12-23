"""Let Freerouting rework a routed board's own copper (16 Dec 2026, study/SPLIT.md "Freerouting continuation").
    <KiCad python> tools/dsn_unprotect.py <board.dsn> <placed.kicad_pcb>
gen/pcb_build.py dsn marks every wire and via in the DSN (type protect), so on a routed board Freerouting can only
route around what is there. Here only the builder's copper stays protected: wires and vias that are on the placed
board (fan-out stubs and vias, QFN escapes, power via fields), matched by net and position within 2 um. Everything
the routers added goes back to (type route): Freerouting may rip it up and route it again. The DSN is rewritten.
"""
import os, re, sys
import pcbnew

dsn, placed = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(placed)
um = lambda v: v / 1000.0                     # KiCad nm -> um; the DSN is in um with y negated
vias, segs = set(), set()
q = lambda x, y: (round(x / 2), round(y / 2))
for t in b.GetTracks():
    n = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        p = t.GetPosition()
        vias.add((n,) + q(um(p.x), -um(p.y)))
    else:
        a, e = t.GetStart(), t.GetEnd()
        k = sorted([q(um(a.x), -um(a.y)), q(um(e.x), -um(e.y))])
        segs.add((n, b.GetLayerName(t.GetLayer())) + tuple(k))


def near(key_set, key):
    n, rest = key[0], key[1:]
    return key in key_set


s = open(dsn).read()
w = s.index("(wiring")
head, wiring = s[:w], s[w:]
kept = freed = 0


def wire(m):
    global kept, freed
    layer, pts, net = m.group(1), [float(v) for v in m.group(2).split()], m.group(3).strip('"')
    xy = list(zip(pts[1::2], pts[2::2]))      # pts[0] is the width
    ok = len(xy) == 2 and any(
        (net, layer) + tuple(sorted([(round(a[0] / 2) + i, round(a[1] / 2) + j), (round(e[0] / 2) + k, round(e[1] / 2) + l)])) in segs
        for a, e in [tuple(xy)] for i in (-1, 0, 1) for j in (-1, 0, 1) for k in (-1, 0, 1) for l in (-1, 0, 1))
    if ok:
        kept += 1
        return m.group(0)
    freed += 1
    return m.group(0).replace("(type protect)", "(type route)")


def via(m):
    global kept, freed
    x, y, net = float(m.group(1)), float(m.group(2)), m.group(3).strip('"')
    ok = any((net, round(x / 2) + i, round(y / 2) + j) in vias for i in (-1, 0, 1) for j in (-1, 0, 1))
    if ok:
        kept += 1
        return m.group(0)
    freed += 1
    return m.group(0).replace("(type protect)", "(type route)")


wiring = re.sub(r"\(wire \(path (\S+) ([-\d.\s]+)\)\(net ([^)]+)\)\(type protect\)\)", wire, wiring)
wiring = re.sub(r'\(via "[^"]+"\s+([-\d.]+) ([-\d.]+) \(net ([^)]+)\)\(type protect\)\)', via, wiring)
open(dsn, "w").write(head + wiring)
print("builder copper kept protected: %d; router copper made movable: %d" % (kept, freed))
sys.stdout.flush()
os._exit(0)
