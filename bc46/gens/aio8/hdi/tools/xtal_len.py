"""Copper length of the nets that must stay short: crystals, buck switch node, VTX loop filter. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/xtal_len.py <board> [<reference board>]
Prints track length, vias and the straight pad-to-pad span (spanning tree) per net; WARN over 2 x span + 2 mm or any via on HSE."""
import os, sys, pcbnew
NET = ["HSE_IN", "HSE_OUT", "OSD_XI", "OSD_XO", "VTX_X1", "VTX_X2", "ESP_XP", "ESP_XP2", "ESP_XN", "SX_XTA", "SX_XTB", "BUCK_SW", "BUCK_BOOT", "BUCK_FB", "VTX_LF", "VTX_CP", "VTX_VT"]
T = pcbnew.ToMM


def rows(f):
    b = pcbnew.LoadBoard(f); r = {}
    for n in NET:
        q = [(T(p.GetPosition().x), T(p.GetPosition().y)) for fp in b.GetFootprints() for p in fp.Pads() if p.GetNetname() == n]
        if not q:
            continue
        inn, span = [q.pop()], 0
        while q:
            d, i = min((min(((a[0] - c[0]) ** 2 + (a[1] - c[1]) ** 2) ** .5 for c in inn), k) for k, a in enumerate(q)); span += d; inn.append(q.pop(i))
        t = [t for t in b.GetTracks() if t.GetNetname() == n]
        r[n] = (sum(T(x.GetLength()) for x in t if x.GetClass() != "PCB_VIA"), sum(x.GetClass() == "PCB_VIA" for x in t), span)
    return r


A = [rows(f) for f in sys.argv[1:]]; bad = 0
for n in A[0]:
    l, v, s = A[0][n]; w = l > 2 * s + 2 or (n.startswith("HSE") and v); bad += w
    print("%-4s %-9s %5.1f mm, %d vias, span %4.1f mm%s" % ("WARN" if w else "ok", n, l, v, s, "   (reference %.1f mm, %d vias)" % A[1][n][:2] if len(A) > 1 and n in A[1] else ""))
print("xtal_len: %d nets, %s" % (len(A[0]), "PASS" if not bad else "WARN (%d)" % bad)); sys.stdout.flush(); os._exit(0)
