"""HDI version (tools/nego_hdi.c: laser F-In1 and In6-B, buried In1-In6). Write the router's result into a board: routed nets lose their movable copper (in.txt.mov.json) and get the new.
    <KiCad python> tools/kpy.py tools/nego_apply.py <board in> <in.txt> <out.txt> <board out>
Fixed copper stays. Refills the zones and saves. Judge the result with tools/drc.sh."""
import json, math, os, sys
import pcbnew
src, inp, res, dst = sys.argv[1:5]
mov = json.load(open(inp + ".mov.json")); b = pcbnew.LoadBoard(src)
rows = [l.split() for l in open(res) if l[0] in "RSV"]
nets = {r[1] for r in rows if r[0] == "R"}
gone = {u for n in nets for u in mov.get(n, [])}
dead = [t for t in b.GetTracks() if t.m_Uuid.AsString() in gone]
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(float(x) + 100), pcbnew.FromMM(float(y) + 100))
LY = [b.GetLayerID(n) for n in open(inp).readline().split()[1:]]          # "#L F.Cu In2.Cu ..."
code = {n: b.FindNet(n.replace("~K", "")) for n in nets}
PL = {}
for z in b.Zones():
    if not z.GetIsRuleArea() and z.GetAssignedPriority() < 2:
        PL.setdefault(z.GetNetname(), []).append(z.GetLayer())


def ring(x, y, layers):            # no pour of the sense net round a Kelvin via: it must not touch the plane
    z = pcbnew.ZONE(b); z.SetIsRuleArea(True); ls = pcbnew.LSET()
    for l in layers:
        ls.AddLayer(l)
    z.SetLayerSet(ls); z.SetDoNotAllowZoneFills(True)
    for f in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints):
        f(False)
    o = z.Outline(); o.NewOutline()
    for i in range(16):
        o.Append(int(x + 340000 * math.cos(i * math.pi / 8)), int(y + 340000 * math.sin(i * math.pi / 8)))
    b.Add(z)


for t in dead:
    b.Remove(t)
BURIED = getattr(pcbnew, "VIATYPE_BURIED", None) or getattr(pcbnew, "VIATYPE_BLIND", None) or pcbnew.VIATYPE_BLIND_BURIED
n = [0, 0]
for r in rows:
    if r[0] == "S":
        t = pcbnew.PCB_TRACK(b); t.SetStart(P(r[4], r[5])); t.SetEnd(P(r[6], r[7])); t.SetWidth(pcbnew.FromMM(float(r[3]))); t.SetLayer(LY[int(r[2])])
    elif r[0] == "V":
        t = pcbnew.PCB_VIA(b); t.SetPosition(P(r[2], r[3])); t.SetWidth(pcbnew.FromMM(float(r[4]))); t.SetDrill(pcbnew.FromMM(float(r[5])))
    else:
        continue
    if r[0] == "V" and len(r) > 6:
        k = int(r[6]); t.SetViaType(pcbnew.VIATYPE_MICROVIA if k != 1 else BURIED); t.SetLayerPair(*((LY[0], LY[1]), (LY[1], LY[-2]), (LY[-2], LY[-1]))[k])
    t.SetNet(code[r[1]]); b.Add(t)
    if r[1].endswith("~K"):
        t.SetLocked(True)
        if r[0] == "V":
            lys = [l for l in PL.get(r[1][:-2], []) if l not in (pcbnew.F_Cu, pcbnew.B_Cu)]
            if lys:
                ring(t.GetPosition().x, t.GetPosition().y, lys)
    n[r[0] == "V"] += 1
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
b.Save(dst)
print("applied %d nets: -%d items, +%d tracks, +%d vias" % (len(nets), len(dead), n[0], n[1]))
sys.stdout.flush(); os._exit(0)
