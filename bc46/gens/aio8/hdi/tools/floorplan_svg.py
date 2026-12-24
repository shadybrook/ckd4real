"""Draw a BC46 placed board as an SVG floorplan: F parts blue, B parts red, ICs labelled, groups shaded.
    <KiCad python> bc46/tools/floorplan_svg.py <board.kicad_pcb> <out.svg>"""
import sys, pcbnew
sys.path.insert(0, __file__.rsplit("/tools/", 1)[0] + "/gen")
import bc46
b = pcbnew.LoadBoard(sys.argv[1]); T = lambda v: pcbnew.ToMM(v) - 100; S = 18
esc = {p["ref"]: n for n, (a, e) in bc46._ESC_BLOCK.items() for p in bc46.PARTS[a:e]}
nets = {p["ref"]: {v for k, v in p["nets"].items() if k != "by_name" and v} for p in bc46.PARTS}
def grp(r):
    if r in esc: return "E%d" % esc[r]
    s = nets.get(r, set())
    if any(n.startswith(("SX_", "ESP_", "3V3_RF")) for n in s): return "RF"
    if any(n.startswith(("VTX", "VID", "OSD", "PA_", "3V3_VTX")) for n in s): return "VTX"
    return "FC"
col = {"E1": "#d62728", "E2": "#ff7f0e", "E3": "#8c564b", "E4": "#e377c2", "RF": "#2ca02c", "VTX": "#9467bd", "FC": "#1f77b4"}
sides = sys.argv[3].split(",") if len(sys.argv) > 3 else ["F", "B"]
out = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="Helvetica">' % (len(sides) * (46 * S + 20) + 20, 46 * S + 40)]
for k, side in enumerate(sides):
    ox = 20 + k * (46 * S + 20)
    out.append('<rect x="%d" y="20" width="%d" height="%d" fill="#fafafa" stroke="#000"/>' % (ox, 46 * S, 46 * S))
    out.append('<text x="%d" y="14" font-size="14">%s side (as seen from top)</text>' % (ox, side))
    for f in b.GetFootprints():
        if (side == "B") != f.IsFlipped():
            continue
        r = f.GetReference(); bb = f.GetBoundingBox(False)
        x0, y0, w, h = T(bb.GetLeft()), T(bb.GetTop()), pcbnew.ToMM(bb.GetWidth()), pcbnew.ToMM(bb.GetHeight())
        ic = len(f.Pads()) >= 8 and not r.startswith(("H", "J"))
        c = "#999" if r.startswith(("H", "P", "J")) else col[grp(r)]
        out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" fill-opacity="%.2f" stroke="%s"/>'
                   % (ox + x0 * S, 20 + y0 * S, w * S, h * S, c, 0.55 if ic else 0.25, c))
        if ic:
            out.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="none" stroke="%s" stroke-dasharray="4 3"/>'
                       % (ox + (x0 - 1.2) * S, 20 + (y0 - 1.2) * S, (w + 2.4) * S, (h + 2.4) * S, c))
            out.append('<text x="%.1f" y="%.1f" font-size="11">%s %s</text>' % (ox + x0 * S, 20 + y0 * S - 2, r, f.GetValue()[:8]))
out.append("</svg>")
open(sys.argv[2], "w").write("\n".join(out))
