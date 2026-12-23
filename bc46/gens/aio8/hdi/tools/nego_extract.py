"""Board -> text input of tools/nego.c (negotiated-congestion router, 22 Dec 2026).
    <KiCad python> tools/kpy.py tools/nego_extract.py <board.kicad_pcb> <drc.json> <netlist.json> <out.txt> [free,nets]
Fixed: locked copper (ESC template, RF template), every power / rail / plane / RF / HSE / USB net, power zones. All
other tracks and vias are movable. A fixed net with an open keeps its copper and only gets new copper that joins its
islands. [free,nets]: nets taken off the fixed list (never RF, HSE, GND, planes or power).
Lines: N id name movable kind plane todo | S net layer w x1 y1 x2 y2 fixed term | V net x y d drill fixed term
       P net layer type term n x y ... (type 0 pad, 1 zone, 2 no track, 3 no via) | H net x y drill | R x1 y1 x2 y2 cost
Coordinates mm from the board corner. term: island number within the net, -1 none.
"""
import collections, json, os, re, sys
import pcbnew
from shapely.geometry import Polygon, LineString, Point
from shapely.strtree import STRtree

brd, drcf, nlf, out = sys.argv[1:5]
FREE = set(filter(None, sys.argv[5].split(","))) if len(sys.argv) > 5 else set()
HERE = os.path.dirname(os.path.abspath(__file__))
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open(os.path.join(HERE, "..", "gen", "bc46.py")).read(), re.M).group(1)))
HSE = {"HSE_IN", "HSE_OUT"}
nl = json.load(open(nlf))
b = pcbnew.LoadBoard(brd)
T = lambda v: v / 1e6 - 100.0
SIG = [n for n in ["F.Cu"] + ["In%d.Cu" % i for i in range(1, b.GetCopperLayerCount() - 1)] + ["B.Cu"] if n not in nl["plane_nets"]]
LID = {n: i for i, n in enumerate(SIG)}
planes = {n: l for l, n in nl["plane_nets"].items()}; PLANE_LAYERS = set(nl["plane_nets"])
power = set(nl["power_nets"])
FIX = power | set(nl.get("rail_nets", [])) | set(planes) | RF | HSE | {"USB_DP", "USB_DM"}
FIX |= {n for n in {t.GetNetname() for t in b.GetTracks()} if n.startswith("USB_D")}
FIX -= (FREE - power - RF - HSE - set(planes))
opens = collections.Counter()
for u in json.load(open(drcf))["unconnected_items"]:
    m = re.search(r"\[([^\]]+)\]", u["items"][0]["description"])
    opens[m.group(1)] += 1
CAPPED = sum(opens.values()) >= 499      # KiCad lists at most 499 opens: the rest are found by their pad islands
poly = lambda ps, k: [(T(ps.Outline(k).CPoint(i).x), T(ps.Outline(k).CPoint(i).y)) for i in range(ps.Outline(k).PointCount())]
MOV = collections.defaultdict(list)
RAIL = set(nl.get("rail_nets", []))
items = collections.defaultdict(list)      # net -> [dict(kind, layers, geom, line, pad, fixed)]
holes, extra = [], []
for f in b.GetFootprints():
    for pd in f.Pads():
        n = pd.GetNetname()
        if pd.HasHole():
            holes.append((n, T(pd.GetPosition().x), T(pd.GetPosition().y), max(pd.GetDrillSize().x, pd.GetDrillSize().y) / 1e6))
        if pd.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH:
            continue
        for l in SIG:
            ly = b.GetLayerID(l)
            if pd.IsOnLayer(ly) and pd.FlashLayer(ly):
                ps = pcbnew.SHAPE_POLY_SET()
                pd.TransformShapeToPolygon(ps, ly, 0, pcbnew.FromMM(0.002), pcbnew.ERROR_OUTSIDE)
                for k in range(ps.OutlineCount()):
                    pts = poly(ps, k)
                    items[n].append(dict(k="P", lay=[l], th=pd.HasHole(), g=Polygon(pts).buffer(0), pts=pts, ty=0, fixed=1,
                                         pad=(f.GetReference(), pd.GetNumber())))
for t in b.GetTracks():
    n = t.GetNetname(); wide = t.GetClass() != "PCB_VIA" and t.GetWidth() > 160000 or t.GetClass() == "PCB_VIA" and t.GetDrillValue() > 210000
    fx = int(t.IsLocked() or n in FIX or (n in RAIL and wide))       # a freed rail keeps its wide copper
    # via kind for nego_hdi.c (23 Dec 2026): 0 laser F side, 1 buried, 2 laser B side, -1 through. Before, every existing via
    # went in as -1, which that router used as an array index: a kept laser via sat on the wrong layer's map.
    vk = -1
    if t.GetClass() == "PCB_VIA" and t.GetViaType() == pcbnew.VIATYPE_MICROVIA:
        vk = 0 if t.TopLayer() == pcbnew.F_Cu else 2
    elif t.GetClass() == "PCB_VIA" and not (t.TopLayer() == pcbnew.F_Cu and t.BottomLayer() == pcbnew.B_Cu):
        vk = 1
    if nl.get("hdi") and t.GetClass() == "PCB_VIA" and vk < 0:
        fx = 1                                                      # that router has no movable through via
    if not fx:
        MOV[n].append(t.m_Uuid.AsString())
    if t.GetClass() == "PCB_VIA":
        x, y, d, dr = T(t.GetPosition().x), T(t.GetPosition().y), t.GetWidth(pcbnew.F_Cu) / 1e6, t.GetDrillValue() / 1e6
        items[n].append(dict(k="V", lay={0: SIG[:2], 1: SIG[1:-1], 2: SIG[-2:]}.get(vk, SIG), g=Point(x, y).buffer(d / 2), v=(x, y, d, dr), vk=vk, fixed=fx))
    else:
        s, e, w, l = t.GetStart(), t.GetEnd(), t.GetWidth() / 1e6, b.GetLayerName(t.GetLayer())
        c = (T(s.x), T(s.y), T(e.x), T(e.y))
        g = (LineString([c[:2], c[2:]]) if c[:2] != c[2:] else Point(c[:2])).buffer(w / 2)
        items[n].append(dict(k="S", lay=[l], g=g, s=c, w=w, fixed=fx))
# Kelvin sense lines (NEGO_KELVIN=file.json: [{"net","ref","pad","tap":[x,y]}]): the pad and a tap via (already on the
# board, locked) become their own net "<net>~K"; the rest of <net> is an obstacle to it, and it stays off the layers
# where <net> is poured. tools/nego_apply.py puts the copper on <net> and rings its vias where the planes carry <net>.
KEL = json.load(open(os.environ["NEGO_KELVIN"])) if os.environ.get("NEGO_KELVIN") else []
for k in KEL:
    kn = k["net"] + "~K"
    for i in list(items[k["net"]]):
        if i.get("pad") == (k["ref"], k["pad"]) or (i["k"] == "V" and abs(i["v"][0] - k["tap"][0]) + abs(i["v"][1] - k["tap"][1]) < 0.01):
            items[k["net"]].remove(i); items[kn].append(i); i["fixed"] = 1
zl = list(b.Zones()) + [z for f in b.GetFootprints() for z in f.Zones()]
for z in zl:
    for ly in z.GetLayerSet().Seq():
        l = b.GetLayerName(ly)
        if l not in LID and not (z.GetNetname() in planes and not z.GetIsRuleArea()):
            continue
        if z.GetIsRuleArea():
            ps = z.Outline()
            for k in range(ps.OutlineCount()):
                for bad, ty in ((z.GetDoNotAllowTracks(), 2), (z.GetDoNotAllowVias(), 3)):
                    if bad:
                        extra.append((LID[l], ty, poly(ps, k)))
            continue
        ps = pcbnew.SHAPE_POLY_SET(z.GetFilledPolysList(ly))
        ps.Unfracture()                       # fills are stored fractured (holes cut open): shapely would drop parts
        for k in range(ps.OutlineCount()):
            pts = poly(ps, k)
            hs = [[(T(ps.Hole(k, h).CPoint(i).x), T(ps.Hole(k, h).CPoint(i).y)) for i in range(ps.Hole(k, h).PointCount())]
                  for h in range(ps.HoleCount(k))]
            items[z.GetNetname()].append(dict(k="Z", lay=[l], g=Polygon(pts, hs).buffer(0), pts=pts, ty=1, fixed=1,
                                              pour=z.GetAssignedPriority() < 2, plane=l not in LID))
for k in KEL:
    opens[k["net"] + "~K"] = 1
names = sorted(set(items) - {""})
ids = {n: i + 1 for i, n in enumerate(names)}
ids[""] = 65000


def islands(its):
    """Connected copper: list of index lists."""
    par = list(range(len(its)))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]; a = par[a]
        return a
    tr = STRtree([i["g"] for i in its])
    for a, i in enumerate(its):
        for c in tr.query(i["g"]):
            c = int(c); j = its[c]
            if c <= a:
                continue
            same = set(i["lay"]) & set(j["lay"]) or (i["k"] == "V" and i.get("vk", -1) not in (0, 2) and j["k"] == "Z") or (j["k"] == "V" and j.get("vk", -1) not in (0, 2) and i["k"] == "Z") or \
                (i.get("th") and j["k"] == "Z") or (j.get("th") and i["k"] == "Z") or (i.get("th") and j.get("th") and i["pad"] == j["pad"])
            if same and i["g"].intersects(j["g"]):
                par[find(a)] = find(c)
    r = collections.defaultdict(list)
    for a in range(len(its)):
        r[find(a)].append(a)
    return list(r.values())


L = []
stats = collections.Counter()
for n in names:
    its = items[n]; mov = int(n not in FIX)
    for i in its:
        i["t"] = -1
    base = [i for i in its if i["fixed"]]
    todo, nt = 0, 0
    if mov or n in opens:
        isl = islands(base)
        isl = [c for c in isl if n.endswith("~K") or any(base[a]["k"] == "P" for a in c) or (not mov and any(base[a]["k"] in "Z" for a in c))]
        isl.sort(key=lambda c: -len(c))
        if n in planes:                       # the island on the plane is the goal: number it 0
            isl.sort(key=lambda c: not any(base[a].get("plane") for a in c))
        for k, c in enumerate(isl):
            for a in c:
                base[a]["t"] = k
        nt = len(isl)
        if os.environ.get("NEGO_DEBUG") == n:
            for c in isl:
                print(len(c), [(base[a]["k"], base[a].get("pad"), base[a]["lay"][0]) for a in c][:4])
        todo = int(n in opens or (CAPPED and mov and nt > 1 and all(i["fixed"] for i in its)))
    kind = 1 if n.endswith("~K") else 0
    if n in power:
        kind = 1 if re.match(r"E\d_PH_|VBAT_IN", n) else 2
    L.append("N %d %s %d %d %d %d %d" % (ids[n], n, mov, kind, int(n in planes), todo, nt))
    stats["movable" if mov else "fixed"] += 1
    if todo:
        print("open net %-14s %s islands %d kind %d" % (n, "movable" if mov else "fixed  ", nt, kind))
for n in sorted(items):
    for i in items[n]:
        d = ids[n]; t = i.get("t", -1)
        if i["k"] == "S":
            L.append("S %d %d %.6f %.6f %.6f %.6f %.6f %d %d" % ((d, LID[i["lay"][0]], i["w"]) + i["s"] + (i["fixed"], t)) if i["lay"][0] in LID else "#")
        elif i["k"] == "V":
            L.append("V %d %.6f %.6f %.4f %.4f %d %d %d" % ((d,) + i["v"] + (i["fixed"], t, i.get("vk", -1))))
        elif i["k"] == "P" or (i["k"] == "Z" and not i["pour"]):
            L.append("P %d %d %d %d %d %s" % (d, LID[i["lay"][0]], i["ty"], t, len(i["pts"]), " ".join("%.5f %.5f" % p for p in i["pts"])))
for l, ty, pts in extra:
    L.append("P 65001 %d %d -1 %d %s" % (l, ty, len(pts), " ".join("%.5f %.5f" % p for p in pts)))
for n, x, y, d in holes:
    L.append("H %d %.5f %.5f %.4f" % (ids[n], x, y, d))
for n in RF | HSE:
    for i in items.get(n, []):
        if i["k"] == "S" and i["lay"][0] == "F.Cu":
            L.append("R %.4f %.4f %.4f %.4f %.2f" % (i["s"] + (6.0 if n in RF else 3.0,)))
json.dump(MOV, open(out + ".mov.json", "w"))
for k in KEL:
    L.insert(0, "M %d %d" % (ids[k["net"] + "~K"], sum(1 << LID[b.GetLayerName(z.GetLayer())] for z in b.Zones() if z.GetNetname() == k["net"]
                                                        and z.GetAssignedPriority() < 2 and b.GetLayerName(z.GetLayer()) in LID)))
L.insert(0, "#L " + " ".join(SIG)); L.insert(1, "#B %g" % nl["board"]["size"][0])
open(out, "w").write("\n".join(L) + "\n")
print("extracted", dict(stats), "lines", len(L), "opens", sum(opens.values()))
sys.stdout.flush(); os._exit(0)
