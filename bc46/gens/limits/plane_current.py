"""Battery current through the planes by board side, with the formula of loop/check_esc_current.py (IPC-2221, 61 um inner, 35 um outer,
20 C rise continuous / 40 C burst). Pure arithmetic.  python3 gens/limits/plane_current.py"""
import math, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import size_thermal as st
ipc = lambda A, dT, inner: (0.024 if inner else 0.048) * dT ** .44 * A ** .725
def w_need(I, dT, n, inner=True, t=61e-3):            # width per layer (mm) when n equal layers share I
    a = (I / n / ((0.024 if inner else 0.048) * dT ** .44)) ** (1 / .725)
    return a * 0.0254 ** 2 / t
print("copper width needed PER LAYER, inner 61 um (mm): total width = n x this")
for I, dT, what in ((40, 20, "40 A continuous"), (60, 40, "60 A burst"), (20, 20, "20 A continuous (two far ESCs)"), (30, 40, "30 A burst (two far ESCs)")):
    print("  %-34s 1 layer %5.1f   2 layers %5.1f   3 layers %5.1f" % (what, *[w_need(I, dT, n) for n in (1, 2, 3)]))
print("line across the middle of the board, far two ESCs (20 / 30 A), inner layers only, worst net of the pair's ESC (2 layers):")
for s in (46.1, 40.1, 36.1, 32.1):
    cz = st.cover_at(st.COVER_FINZ, s)
    for net, ly in (("VBAT", ("In3", "In4")), ("GND", ("In1", "In2"))):
        need = max(w_need(20, 20, 2), w_need(30, 40, 2)); have = [s * cz[l] for l in ly]
        cap = sum(ipc(w / .0254 * 61 / 25.4, 20, True) for w in have)
        capb = sum(ipc(w / .0254 * 61 / 25.4, 40, True) for w in have)
        cap1, cap1b = ipc(have[-1 if net == "VBAT" else 0] / .0254 * 61 / 25.4, 20, True), ipc(have[-1 if net == "VBAT" else 0] / .0254 * 61 / 25.4, 40, True)
        print("  %.0f mm %-4s copper across %s mm (coverage %s) -> %.0f A / %.0f A burst; one plane only %.0f / %.0f A" % (
            s, net, " + ".join("%.1f" % h for h in have), "/".join("%.2f" % cz[l] for l in ly), cap, capb, cap1, cap1b))
print("entry circles, half plane at the board edge: r where one / two / three inner layers at 80 % copper carry 60 A burst (all four ESCs):")
for n in (1, 2, 3):
    print("  %d layer(s): r >= %.1f mm" % (n, w_need(60, 40, n) / (math.pi * .8)))
