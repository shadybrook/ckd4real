"""Prove what a nego run left alone: every fixed item of the start board must still be on the result.
    <KiCad python> tools/kpy.py tools/nego_diff.py <start.kicad_pcb> <result.kicad_pcb>"""
import collections, os, re, sys, pcbnew
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open("gen/bc46.py").read(), re.M).group(1)))
def load(f):
    b = pcbnew.LoadBoard(f); it = collections.Counter(); lk = set(); vip = 0
    for t in b.GetTracks():
        p = tuple(sorted([(t.GetStart().x, t.GetStart().y), (t.GetEnd().x, t.GetEnd().y)]))
        k = (t.GetNetname(), t.GetClass(), t.GetLayer() if t.GetClass() != "PCB_VIA" else -1, p, t.GetWidth(pcbnew.F_Cu) if t.GetClass() == "PCB_VIA" else t.GetWidth()); it[k] += 1
        if t.IsLocked(): lk.add(k)
    pads = [(p.GetNetname(), p.GetPosition().x, p.GetPosition().y, f_.GetReference()) for f_ in b.GetFootprints() for p in f_.Pads()]
    v = {k[3][0] for k in it if k[1] == "PCB_VIA"}
    sm = [(p, f_.GetReference(), p.GetNumber()) for f_ in b.GetFootprints() for p in f_.Pads() if not p.HasHole()]
    inpad = {(r, n, x) for x in v for p, r, n in sm if abs(p.GetPosition().x - x[0]) < 4e6 and abs(p.GetPosition().y - x[1]) < 4e6 and p.HitTest(pcbnew.VECTOR2I(*x))}
    return it, lk, sorted(pads), inpad
a, la, pa, ia = load(sys.argv[1]); b, lb, pb, ib = load(sys.argv[2])
gone = a - b; new = b - a
g = collections.Counter(k[0] for k in gone.elements()); n = collections.Counter(k[0] for k in new.elements())
prot = lambda x: x in RF or x.startswith(("HSE_", "USB_D", "VBAT", "V5", "LDO_IN", "VBUS", "BUCK_SW", "GND")) or re.match(r"E\d_PH_", x)
print("pads / placement identical:", pa == pb, "" if pa == pb else "| old pads lost: %s, new: %s" % ([p for p in pa if p not in set(pb)][:5] or "none", sorted({p[3] for p in pb if p not in set(pa)})))
print("locked items lost:", len([k for k in la if k in gone]), "of", len(la))
print("protected nets with copper removed:", {x: c for x, c in g.items() if prot(x)} or "none")
print("protected nets with copper added:", {x: c for x, c in n.items() if prot(x)} or "none")
print("nets changed: %d, items -%d +%d; vias in SMD pads new: %s" % (len(set(g) | set(n)), sum(g.values()), sum(n.values()), sorted((r, m) for r, m, _ in ib - ia) or "none"))
sys.stdout.flush(); os._exit(0)
