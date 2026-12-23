"""Which pads never got copper out (BC46 Generation 2, 14 Dec 2026).

    <KiCad python> bc46/tools/escape_audit.py <routed.kicad_pcb> [out.json]

A pad is "stranded" when it has a net shared with other pads, the net is not fully connected, and nothing but the
pad itself sits in its connectivity cluster: no track, via, zone or other pad reaches it. For each stranded pad it
reports the part, pad, layer, pitch to the nearest other-net pad, and whether a 0.35 / 0.20 via fits within
1.2 mm of the pad under the board rules (copper 0.10, hole-to-copper 0.25), which tells a spacing problem from a
router problem.
"""
import json
import math
import sys
from collections import Counter, defaultdict

import pcbnew

TO = pcbnew.ToMM
VD, VH, CLR, HCLR = 0.35, 0.20, 0.10, 0.25


def main():
    b = pcbnew.LoadBoard(sys.argv[1])
    out = sys.argv[2] if len(sys.argv) > 2 else None
    # via room is judged on the placed board (before routing) when given, so routed copper does not hide room
    rb = pcbnew.LoadBoard(sys.argv[3]) if len(sys.argv) > 3 else b
    b.BuildConnectivity()
    conn = b.GetConnectivity()
    pads = [p for f in b.GetFootprints() for p in f.Pads()]
    netpads = Counter(p.GetNetname() for p in pads if p.GetNetCode() > 0)
    # obstacles for the via-room test: pads (copper), tracks, vias with their holes, per layer group
    items = []
    rpads = [p for f in rb.GetFootprints() for p in f.Pads()]
    for p in rpads:
        bb = p.GetBoundingBox()
        items.append(("pad", p.GetNetname(), TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()), TO(bb.GetBottom()),
                      p.GetDrillSizeX() > 0, p.IsOnLayer(pcbnew.F_Cu), p.IsOnLayer(pcbnew.B_Cu)))
    for t in rb.GetTracks():
        bb = t.GetBoundingBox()
        isv = t.GetClass() == "PCB_VIA"
        items.append(("via" if isv else "trk", t.GetNetname(), TO(bb.GetLeft()), TO(bb.GetTop()), TO(bb.GetRight()),
                      TO(bb.GetBottom()), isv, True if isv else t.GetLayer() == pcbnew.F_Cu,
                      True if isv else t.GetLayer() == pcbnew.B_Cu))
    grid = defaultdict(list)
    for it in items:
        for gx in range(int(it[2]) - 1, int(it[4]) + 2):
            for gy in range(int(it[3]) - 1, int(it[5]) + 2):
                grid[(gx, gy)].append(it)

    def via_fits(x, y, net):
        r = VD / 2
        for it in grid[(int(x), int(y))]:
            if it[1] == net and it[0] != "pad":
                continue
            dx = max(it[2] - x, 0, x - it[4])
            dy = max(it[3] - y, 0, y - it[5])
            d = math.hypot(dx, dy)
            need = r + CLR if it[1] != net else 0
            need = max(need, VH / 2 + HCLR) if it[1] != net else need   # hole to other copper
            if it[6] and it[1] != net:
                need = max(need, r + 0.25)                              # hole to hole
            if d < need:
                return False
        return True

    stranded = []
    for p in pads:
        net = p.GetNetname()
        if p.GetNetCode() <= 0 or netpads[net] < 2 or p.GetDrillSizeX() > 0:
            continue
        others = [i for i in conn.GetConnectedItems(p) if i.m_Uuid != p.m_Uuid]
        if others:
            continue
        x, y = TO(p.GetPosition().x), TO(p.GetPosition().y)
        bb = p.GetBoundingBox()
        reach = 1.2
        room = None
        best = None
        for k in range(0, 49):
            a = k * math.pi / 24 if k else 0
            for rr in (0.45, 0.6, 0.8, 1.0, reach):
                vx, vy = x + rr * math.cos(a), y + rr * math.sin(a)
                if via_fits(vx, vy, net):
                    d = math.hypot(vx - x, vy - y)
                    if best is None or d < best:
                        best = d
                    break
        room = best
        near = min((math.hypot(TO(q.GetPosition().x) - x, TO(q.GetPosition().y) - y) for q in pads
                    if q.GetParentFootprint() == p.GetParentFootprint() and q.GetNetname() != net
                    and q.m_Uuid != p.m_Uuid), default=None)
        f = p.GetParentFootprint()
        stranded.append({"ref": f.GetReference(), "value": f.GetValue(), "pad": p.GetNumber(), "net": net,
                         "side": "F" if p.IsOnLayer(pcbnew.F_Cu) else "B", "x": round(x - 100, 2),
                         "y": round(y - 100, 2), "pitch": round(near, 2) if near else None,
                         "via_room_mm": round(room, 2) if room is not None else None})
    by_part = Counter("%s %s" % (s["ref"], s["value"]) for s in stranded)
    no_room = [s for s in stranded if s["via_room_mm"] is None]
    print("stranded pads: %d on %d parts; no via spot within 1.2 mm: %d" % (len(stranded), len(by_part), len(no_room)))
    print("by part:", by_part.most_common(25))
    print("by value:", Counter(s["value"] for s in stranded).most_common(15))
    if out:
        json.dump(stranded, open(out, "w"), indent=0)


if __name__ == "__main__":
    main()
