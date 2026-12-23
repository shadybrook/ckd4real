"""Track length per width on the supply nets, two boards side by side: <KiCad python> tools/kpy.py gens/fc40/widths.py <a> <b>"""
import pcbnew, sys, json, collections
NL = json.load(open("gens/fc40/cad/netlist.json")); P = set(NL["power_nets"]) | set(NL.get("rail_nets", [])) | set(NL["plane_nets"].values()) | {"3V3", "3V3_VTX", "3V3_RF"}
def f(p):
    r = collections.defaultdict(collections.Counter)
    for t in pcbnew.LoadBoard(p).GetTracks():
        if t.GetNetname() in P: r[t.GetNetname()]["via %.2f" % (t.GetWidth(pcbnew.F_Cu) / 1e6) if t.GetClass() == "PCB_VIA" else "%.2f" % (t.GetWidth() / 1e6)] += 1 if t.GetClass() == "PCB_VIA" else t.GetLength() / 1e6
    return r
a, b = f(sys.argv[1]), f(sys.argv[2])
for n in sorted(P):
    if n in a or n in b:
        for q, x in (("a", a), ("b", b)): print("%-10s %s  %s" % (n, q, "  ".join("%s: %.1f" % kv for kv in sorted(x[n].items()))))
