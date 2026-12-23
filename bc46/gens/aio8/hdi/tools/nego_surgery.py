"""Owner-approved edits of protected copper, from a spec file, before tools/nego.py runs. 22 Dec 2026.
    <KiCad python> tools/kpy.py tools/nego_surgery.py <board.kicad_pcb> <spec.json>      # edits the board in place: use a copy
    <KiCad python> tools/kpy.py tools/nego_surgery.py <board.kicad_pcb> --clear <drc.json>   # drop unprotected tracks that clash
Spec: {"unlock": [{"net","box":[x1,y1,x2,y2]}], "remove": [{"net","box","layer"?}], "add": [{"net","layer","w","pts"}],
       "vias": [{"net","at":[x,y]}], "lock": [net], "lock_box": [{"net","box"}], "move": [{"ref","dx","dy"}]}. Board mm; an item is taken only if both of its ends are in the box.
"""
import json, os, re, sys, pcbnew
f, spec = sys.argv[1:3]; b = pcbnew.LoadBoard(f)
T = lambda v: v / 1e6 - 100.0
P = lambda x, y: pcbnew.VECTOR2I(pcbnew.FromMM(x + 100.0), pcbnew.FromMM(y + 100.0))
HARD = re.compile(r"^(HSE_|USB_D|VBAT|V5$|GND$|LDO_IN|VBUS|BUCK_SW|E\d_PH_|VTX_|SX_ANT|3V3)")


def ends(t):
    if t.GetClass() == "PCB_VIA":
        return [(T(t.GetPosition().x), T(t.GetPosition().y))]
    return [(T(t.GetStart().x), T(t.GetStart().y)), (T(t.GetEnd().x), T(t.GetEnd().y))]


def pick(s):
    x1, y1, x2, y2 = s["box"]
    return [t for t in b.GetTracks() if t.GetNetname() == s["net"] and all(x1 <= x <= x2 and y1 <= y <= y2 for x, y in ends(t))
            and (not s.get("layer") or (t.GetClass() != "PCB_VIA" and b.GetLayerName(t.GetLayer()) == s["layer"]))]


if spec == "--clear":
    ids = {i["uuid"] for v in json.load(open(sys.argv[3]))["violations"] for i in v["items"]}
    dead = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids and not t.IsLocked() and not HARD.match(t.GetNetname())]
    print("cleared", sorted({t.GetNetname() for t in dead}), len(dead))
    for t in dead:
        b.Remove(t)
else:
    S = json.load(open(spec)); n = dict(unlock=0, remove=0, add=0, vias=0)
    for s in S.get("unlock", []):
        for t in pick(s):
            t.SetLocked(False); n["unlock"] += 1
    for s in S.get("move", []):                          # a part, by dx / dy; its copper is moved with remove / add / vias
        fp = b.FindFootprintByReference(s["ref"]); fp.Move(pcbnew.VECTOR2I(pcbnew.FromMM(s["dx"]), pcbnew.FromMM(s["dy"])))
        n["move"] = n.get("move", 0) + 1
    dead = [t for s in S.get("remove", []) for t in pick(s)]; n["remove"] = len(dead)
    for t in dead:
        b.Remove(t)
    for s in S.get("add", []):
        for p, q in zip(s["pts"], s["pts"][1:]):
            t = pcbnew.PCB_TRACK(b); t.SetStart(P(*p)); t.SetEnd(P(*q)); t.SetWidth(pcbnew.FromMM(s["w"]))
            t.SetLayer(b.GetLayerID(s["layer"])); t.SetNet(b.FindNet(s["net"])); b.Add(t); n["add"] += 1
    for s in S.get("vias", []):
        v = pcbnew.PCB_VIA(b); v.SetPosition(P(*s["at"])); v.SetWidth(350000); v.SetDrill(200000); v.SetNet(b.FindNet(s["net"])); b.Add(v); n["vias"] += 1
    for t in b.GetTracks():
        if t.GetNetname() in S.get("lock", []):
            t.SetLocked(True)
    for s in S.get("lock_box", []):
        for t in pick(s):
            t.SetLocked(True); n["relock"] = n.get("relock", 0) + 1
    print(n, "locked nets", S.get("lock", []))
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
