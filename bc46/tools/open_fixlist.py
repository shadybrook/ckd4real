"""Hand-finishing list for the opens a board still has: one row per DRC unconnected item, with what kind of fix it
needs and, for a track, which signal layer has a clear straight run and what is in the way on the others.
    <kicad python> tools/open_fixlist.py <board.kicad_pcb> <drc.json> <out.md> [title] [quickfix plan.json]
With a tools/quickfix.py plan (via sites, hole rule and no-via areas checked), a run that is clear but needs a via with
no free site within 1.3 mm of the end is listed apart: it is not a quick fix.
Read-only: the board is loaded, never saved. Checks are first-order: a straight corridor of the net's own existing
track width plus its netclass clearance (0.15 mm minimum on inner layers, .kicad_dru), against other nets' tracks, vias
and pads. Pours refill around new copper, so the GND pours and the In1 / In4 planes are not obstacles; the planes are
not offered for routing. A clear corridor still has to be drawn and DRC-checked in KiCad: bends, neck-downs at fine
pitch pads and via sites near the ends are not modelled.
"""
import collections, json, math, os, re, sys
import pcbnew

board_path, drc_path, out_path = sys.argv[1:4]
title = sys.argv[4] if len(sys.argv) > 4 else os.path.basename(os.path.dirname(os.path.abspath(board_path)))
plan_path = sys.argv[5] if len(sys.argv) > 5 else None
pk = lambda net, a, z: (net, round(a[0], 2), round(a[1], 2), round(z[0], 2), round(z[1], 2))
planned = None
if plan_path:
    planned = {pk(o["open"][0], o["open"][2], o["open"][4]) for o in json.load(open(plan_path))}
b = pcbnew.LoadBoard(board_path)
mm, nm = pcbnew.ToMM, pcbnew.FromMM
bb = b.GetBoardEdgesBoundingBox()
OX, OY = mm(bb.GetLeft()) + 0.05, mm(bb.GetTop()) + 0.05        # board origin (edge line is 0.1 mm wide)
cu = [b.GetLayerName(l) for l in b.GetEnabledLayers().CuStack()]
planes = {b.GetLayerName(z.GetLayer()): z.GetNetname() for z in b.Zones()
          if not z.GetIsRuleArea() and b.GetLayerName(z.GetLayer()).startswith("In")}
SIG = [L for L in cu if L not in planes]
LID = {L: b.GetLayerID(L) for L in cu}
ds = b.GetDesignSettings()
VIA_D, VIA_DRILL = mm(ds.GetCurrentViaSize()), mm(ds.GetCurrentViaDrill())

width = collections.defaultdict(float)          # net -> widest existing track (signal layers)
items = []                                      # (net, kind, layers, shape-getter, label)
for t in b.GetTracks():
    n = t.GetNetname()
    if t.GetClass() == "PCB_VIA":
        items.append((n, "via", set(cu), t, "via"))
    else:
        L = b.GetLayerName(t.GetLayer())
        width[n] = max(width[n], mm(t.GetWidth()))
        items.append((n, "track", {L}, t, "track"))
for fp in b.GetFootprints():
    for p in fp.Pads():
        Ls = {b.GetLayerName(l) for l in p.GetLayerSet().CuStack()} & set(cu)   # through-hole pads list all 32
        items.append((p.GetNetname(), "pad", Ls, p, "%s.%s" % (fp.GetReference(), p.GetNumber())))

def clearance(net, L):
    c = 0.15
    ni = b.FindNet(net)
    if ni:
        try:
            c = max(c if L.startswith("In") else 0.0, mm(ni.GetNetClass().GetClearance()))
        except Exception:
            pass
    return c

def blockers(net, L, a, z, w):
    if L.startswith("In"):
        w = max(w, 0.15)                         # .kicad_dru inner_2oz_track: 0.15 mm minimum inside
    seg = pcbnew.SHAPE_SEGMENT(pcbnew.VECTOR2I(nm(a[0]), nm(a[1])), pcbnew.VECTOR2I(nm(z[0]), nm(z[1])), nm(w))
    c = nm(clearance(net, L))
    hit = []
    for n, kind, Ls, it, label in items:
        if n == net or L not in Ls or not n and kind == "track":
            continue
        if it.GetEffectiveShape(LID[L]).Collide(seg, c - 1):
            hit.append("%s %s" % (n or "(no net)", label) if kind == "pad" else "%s %s" % (n, kind))
    return hit

def via_site(net, p):
    """Other-net copper within clearance of a through via at p, any layer."""
    circ = pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(nm(p[0]), nm(p[1])), nm(VIA_D / 2))
    hit = []
    for n, kind, Ls, it, label in items:
        if n == net:
            continue
        for L in Ls:
            if L in planes:
                continue
            if it.GetEffectiveShape(LID[L]).Collide(circ, nm(clearance(net, L)) - 1):
                hit.append("%s %s (%s)" % (n or "(no net)", label if kind == "pad" else kind, L))
                break
    return hit

def in_own_pad(net, p):
    """Same-net SMD pad on an outer layer that contains p: a via there is via-in-pad."""
    pt = pcbnew.SHAPE_CIRCLE(pcbnew.VECTOR2I(nm(p[0]), nm(p[1])), 1)
    for n, kind, Ls, it, label in items:
        if kind == "pad" and n == net and len(Ls) == 1 and Ls & {"F.Cu", "B.Cu"}:
            L = next(iter(Ls))
            if it.GetEffectiveShape(LID[L]).Collide(pt, 0):
                return label
    return None

PARSE = re.compile(r"^(Pad (\S+) )?\[?(?P<kind>Track|Via|Pad|Zone)?.*?\[(?P<net>[^\]]+)\](?: of (?P<ref>\S+))? on (?P<layer>[^,]+)")
def parse(it):
    d = it["description"]
    net = re.search(r"\[([^\]]+)\]", d).group(1)
    kind = d.split()[0]
    m = re.search(r" on ([A-Za-z0-9.\- ]+?)(?:,|$)", d)
    layer = m.group(1).strip() if m else "?"
    ref = re.search(r" of (\S+)", d)
    pad = re.match(r"Pad (\S+)", d)
    label = ("%s.%s" % (ref.group(1), pad.group(1))) if (ref and pad) else kind.lower()
    return net, kind, layer, label, (it["pos"]["x"], it["pos"]["y"])

drc = json.load(open(drc_path))
rows = []
for u in drc["unconnected_items"]:
    (n1, k1, l1, lab1, a), (n2, k2, l2, lab2, z) = (parse(i) for i in u["items"])
    net = n1
    dist = math.hypot(z[0] - a[0], z[1] - a[1])
    w = round(width.get(net) or 0.15, 3)
    outer = lambda L: L in ("F.Cu", "B.Cu")
    single = lambda L: L in cu
    r = {"net": net, "a": (lab1, l1, a), "z": (lab2, l2, z), "dist": dist, "w": w}
    if dist < 1.0 and l1 != l2 and single(l1) and single(l2):
        p = ((a[0] + z[0]) / 2, (a[1] + z[1]) / 2)
        r["kind"] = "via"
        r["site"] = {"mid": via_site(net, p), "a": via_site(net, a), "z": via_site(net, z)}
        r["vip"] = {k: in_own_pad(net, q) for k, q in (("mid", p), ("a", a), ("z", z))}
    else:
        r["kind"] = "track"
        r["layers"] = {L: blockers(net, L, a, z, w) for L in SIG}
    rows.append(r)

def rel(p):
    return "(%.2f, %.2f)" % (p[0] - OX, p[1] - OY)
def absp(p):
    return "(%.3f, %.3f)" % p

def layer_plan(r):
    clear = [L for L, h in r["layers"].items() if not h]
    la, lz = r["a"][1], r["z"][1]
    if clear:
        same = [L for L in clear if L == la == lz] or [L for L in clear if L in (la, lz)]
        L = (same or clear)[0]
        vias = [e for e, Le in (("start", la), ("end", lz)) if Le in cu and Le != L]
        return L, "clear straight run on %s%s" % (L, "" if not vias else "; via at the %s" % " and ".join(vias))
    L = min(r["layers"], key=lambda k: len(r["layers"][k]))
    return L, "no clear straight run: fewest crossings on %s (%d); dog-leg round them or move them" % (L, len(r["layers"][L]))

vias = [r for r in rows if r["kind"] == "via"]
tracks = sorted([r for r in rows if r["kind"] == "track"], key=lambda r: r["dist"])
clear = [r for r in tracks if any(not h for h in r["layers"].values())]
hard = [r for r in tracks if all(h for h in r["layers"].values())]
def needs_via(r):
    L, _ = layer_plan(r)
    return r["a"][1] != L or r["z"][1] != L
ok = lambda r: planned is None or not needs_via(r) or pk(r["net"], r["a"][2], r["z"][2]) in planned
easy = [r for r in clear if ok(r)]
viablock = [r for r in clear if not ok(r)]

o = []
o.append("# %s: hand-finishing list (%d opens)\n" % (title, len(rows)))
import datetime
o.append("Generated by `tools/open_fixlist.py` from `%s` and `%s` (%s). Read-only: nothing on the board was "
         "changed.\n" % (os.path.relpath(board_path), os.path.relpath(drc_path), datetime.date.today().strftime("%d %b %Y").lstrip("0")))
o.append("- Coordinates: **board** = mm from the board's top-left corner; **KiCad** = absolute, for "
         "Edit > Find / the cursor readout. Board origin in KiCad: (%.2f, %.2f)." % (OX, OY))
o.append("- Width: the net's own widest existing track (power nets keep their width). Clearance: the net's netclass, "
         "0.15 mm minimum on inner layers. Signal layers: %s. Planes (not for routing): %s." %
         (", ".join(SIG), ", ".join("%s %s" % kv for kv in planes.items())))
o.append("- Via: %.2f / %.2f mm through via (the board default)." % (VIA_D, VIA_DRILL))
o.append("- First-order check only: a straight corridor. Draw it in KiCad with the interactive router (X), "
         "then run DRC. A run marked clear can still need a bend at a fine-pitch pad.")
o.append("- \"Via at the start/end\" means the track changes layer near that end. The via site is not checked here: at a "
         "fine-pitch pad (U8 LQFP, U16, U17 QFN) put the via just off the pad with a short escape, never in it.")
o.append("- Width: on inner layers at least 0.15 mm (the .kicad_dru minimum), even where the net's outer tracks are 0.10.")
if planned is not None:
    o.append("- Via sites: checked by tools/quickfix.py (gens/.../quickfix_plan.json): a via needs a spot clear on all "
             "four signal layers, 0.25 mm from every hole and outside no-via areas. Sections 1 and 2b fail that check.")
o.append("- Suggested order: section 1 and 2 first (quick, each one fixes one open), then section 3 by length; after each "
         "group run DRC (Inspect > Design Rules Checker) so a new fix never hides behind an old error.")
if planned is not None and not easy:
    o.append("- **No quick fix is left**: every remaining open needs a neighbouring track or via moved first, or a "
             "rerouted path. Start with section 2b (the track line is already clear; only a via site is missing).")
o.append("")
o.append("Summary: **%d missing vias**, **%d tracks with a clear straight run**, %s**%d tracks with no clear run**.\n"
         % (len(vias), len(easy), ("**%d clear runs with no via site** (quick-fix planner), " % len(viablock)) if planned is not None else "", len(hard)))

o.append("## 1. Missing vias (%d)\n" % len(vias))
o.append("Both ends are copper of the same net on different layers, less than 1 mm apart: a via joins them.\n")
o.append("| # | Net | From | To | Via at (board) | KiCad | Site |")
o.append("|---|---|---|---|---|---|---|")
for i, r in enumerate(vias, 1):
    p = ((r["a"][2][0] + r["z"][2][0]) / 2, (r["a"][2][1] + r["z"][2][1]) / 2)
    s = r["site"]
    site = ("clear at the midpoint" if not s["mid"] else "midpoint blocked by %s; %s" %
            (", ".join(s["mid"][:3]), "clear at the %s-layer end" % r["a"][1] if not s["a"] else
             ("clear at the %s-layer end" % r["z"][1] if not s["z"] else "both ends blocked too: move the via")))
    if planned is not None and pk(r["net"], r["a"][2], r["z"][2]) not in planned:
        site += "; **quick-fix planner found no legal via site** (hole rule, all four signal layers, no via-in-pad): not a quick fix"
    chosen = "mid" if not s["mid"] else ("a" if not s["a"] else ("z" if not s["z"] else None))
    if chosen and r["vip"][chosen]:
        site += "; **via-in-pad on %s**: needs filled and capped vias (JLC via-in-pad option), or a short escape track off the pad and the via beside it" % r["vip"][chosen]
    o.append("| V%d | %s | %s %s | %s %s | %s | %s | %s |" % (i, r["net"], r["a"][0], r["a"][1], r["z"][0], r["z"][1],
             rel(p), absp(p), site))

def track_table(rs, tag):
    o.append("| # | Net | From (board) | To (board) | Length | Width | Plan | In the way on the other layers |")
    o.append("|---|---|---|---|---|---|---|---|")
    for i, r in enumerate(rs, 1):
        L, plan = layer_plan(r)
        others = "; ".join("%s: %s" % (k, ", ".join(sorted(set(v))[:4]) + (" +%d" % (len(set(v)) - 4) if len(set(v)) > 4 else ""))
                           for k, v in r["layers"].items() if k != L and v) or "-"
        if r["layers"][L]:
            plan += ": " + ", ".join(sorted(set(r["layers"][L]))[:5])
        o.append("| %s%d | %s | %s %s %s | %s %s %s | %.1f mm | %.2f | %s | %s |" % (
            tag, i, r["net"], r["a"][0], r["a"][1], rel(r["a"][2]), r["z"][0], r["z"][1], rel(r["z"][2]),
            r["dist"], r["w"], plan, others))

o.append("\n## 2. Tracks with a clear straight run (%d)\n" % len(easy))
o.append("Shortest first. KiCad coordinates for every row are in section 4.\n")
track_table(easy, "T")
if planned is not None:
    o.append("\n## 2b. Clear run, but no via site (%d)\n" % len(viablock))
    o.append("The track line is clear, but the layer change needs a through via, and tools/quickfix.py found no spot "
             "within 1.3 mm of the end (or anywhere within 1.5 mm of the run) clear on all four signal layers, of the "
             "0.25 mm hole rule and of no-via areas. Making room means moving a neighbouring track or via first.\n")
    track_table(viablock, "B")
o.append("\n## 3. Tracks with no clear straight run (%d)\n" % len(hard))
o.append("Every signal layer has other copper on the straight line. The layer with the fewest crossings is named, "
         "with what crosses it; route round them or move a crossing track.\n")
track_table(hard, "H")

o.append("\n## 4. All opens with KiCad coordinates\n")
o.append("| Net | From | KiCad | To | KiCad |")
o.append("|---|---|---|---|---|")
for r in vias + easy + viablock + hard:
    o.append("| %s | %s %s | %s | %s %s | %s |" % (r["net"], r["a"][0], r["a"][1], absp(r["a"][2]),
             r["z"][0], r["z"][1], absp(r["z"][2])))

viol = drc.get("violations", [])
o.append("\n## 5. DRC violations still on the board (%d)\n" % len(viol))
if viol:
    o.append("| Type | Items | Note |")
    o.append("|---|---|---|")
    for v in viol:
        its = "; ".join("%s at %s" % (i["description"], rel((i["pos"]["x"], i["pos"]["y"]))) for i in v["items"])
        o.append("| %s | %s | %s |" % (v["type"], its, v.get("description", "")))

by_net = collections.Counter(r["net"] for r in rows)
o.append("\n## 6. Opens by net\n")
o.append(", ".join("%s %d" % kv for kv in by_net.most_common()))
open(out_path, "w").write("\n".join(o) + "\n")
print("wrote %s: %d vias, %d clear, %d via-blocked, %d blocked" % (out_path, len(vias), len(easy), len(viablock), len(hard)))
sys.stdout.flush()
os._exit(0)      # KiCad 10 pcbnew can segfault in Py_FinalizeEx (16 Dec 2026)
