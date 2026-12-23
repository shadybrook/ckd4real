"""Height and approximate mass of each candidate (Q3). Bare board = laminate + copper by measured coverage; parts = typical masses.
Everything marked EST is an estimate, not a datasheet value. Run: python3 gens/limits/mass_height.py"""
import json, math
D = "gens/limits/"
FR4, CU, MASK = 1.85e-3, 8.96e-3, 1.3e-3                       # g/mm3
T_OUT, T_IN, T_MASK = 0.035, 0.061, 0.025                       # mm (JLC finished inner 2 oz 0.061)
M = [("C_0201", .15), ("R_0201", .15), ("C_0402", 1.5), ("R_0402", 1), ("L_0402", 1.2), ("C_0603", 6), ("LED_0603", 2), ("Walsin", 5),
     ("C_0805", 15), ("R_0805", 5), ("L_0805", 12), ("C_1206", 35), ("R_2512", 80), ("Crystal_SMD_3225", 20), ("Crystal_SMD_2016", 8),
     ("YXC", 8), ("SOT-723", 1), ("SOT-363", 6), ("SOT-23-6", 15), ("Texas_X2SON", 1.5), ("WSON-6", 10), ("WSON-8", 80), ("Bosch_LGA-10", 7),
     ("Bosch_LGA-14", 8), ("QFN-48", 140), ("QFN-40", 100), ("QFN-32", 72), ("QFN-24", 40), ("QFN-20", 40), ("HTSSOP-28", 110),
     ("U.FL", 16), ("TI_SO-PowerPAD", 80), ("L_Sunlord", 150), ("USB_C", 950), ("D_SOD-323", 5), ("D_SOD-523", 1.5), ("D_SMB", 100),
     ("JST_SH", 250), ("LED_SK6812", 5), ("Vishay", 25), ("Pad_", 0), ("MountingHole", 0), ("Fiducial", 0)]          # mg, EST
SOLDER_T = 0.12 * 0.5 * 7.4e-3 * 1.0                            # g per mm2 of paste: 0.12 mm stencil, half metal by volume, EST
paste = {k: v["paste_mm2"] for k, v in json.load(open(D + "joints.json")).items()}
def parts(tag):
    f = json.load(open(D + "facts_%s.json" % tag))["parts"]; g = 0
    for n, q in f.items():
        m = [v for k, v in M if n.startswith(k)]
        assert m, n
        g += q * m[0] / 1000
    return g + paste.get(tag, paste["aio8L"]) * SOLDER_T
def bare(tag, side, t):
    f = json.load(open(D + "facts_%s.json" % tag)); a0 = f["w"] * f["h"]; a = side ** 2 - 4 * math.pi / 4 * 3.2 ** 2
    cu = 0
    for l, c in f["cover"].items():
        cov = c[1] if c[1] < .15 else max(0.05, 1 - (1 - c[1]) * a0 / side ** 2)      # voids stay the same size, as in size_thermal.py
        cu += cov * (T_OUT if l in ("F.Cu", "B.Cu") else T_IN)
    return a * (cu * CU + (t - cu) * FR4 + 2 * T_MASK * MASK), a
top = {k: max(json.load(open(D + "facts_%s.json" % k))["tallest"]["F"])[0] for k in ("esc46", "fc46", "aio8L")}
bot = {k: max(json.load(open(D + "facts_%s.json" % k))["tallest"]["B"])[0] for k in ("esc46", "fc46", "aio8L")}
HW = {7: 4 * .15 + 8 * .10 + .5, 6: 4 * .13 + 8 * .10 + .5}     # 4 M3 nylon standoffs + 8 nylon screws + 8-wire SH cable, EST
print("parts and solder: FC %.2f g, ESC %.2f g, all-in-one %.2f g; pair hardware %.2f g (EST)" % (parts("fc46"), parts("esc46"), parts("aio8L"), HW[7]))
print("tallest: ESC top %.2f bottom %.2f; FC top %.2f bottom %.2f; all-in-one top %.2f bottom %.2f mm" % (top["esc46"], bot["esc46"], top["fc46"], bot["fc46"], top["aio8L"], bot["aio8L"]))
out = {}
for name, tags, side in (("A8 all-in-one 46, 8 L", ["aio8L"], 46), ("A6 all-in-one 46, 6 L", ["aio6L"], 46), ("B pair 46", ["fc46", "esc46"], 46),
                         ("C pair 40", ["fc46", "esc46"], 40), ("D pair 36", ["fc46", "esc46"], 36), ("E pair 32", ["fc46", "esc46"], 32)):
    for t in (1.6, 1.2, 1.0):
        b = [bare(x, side, t)[0] for x in tags]; p = sum(parts(x if x != "aio6L" else "aio8L") for x in tags)
        if len(tags) == 1:
            h = bot["aio8L"] + t + top["aio8L"]; m = sum(b) + p; s = "height %5.2f" % h
        else:
            h = bot["esc46"] + t + 7 + t + top["fc46"]; m = sum(b) + p + HW[7]; s = "height %5.2f (7 mm) %5.2f (6 mm)" % (h, h - 1)
        out["%s %.1f" % (name, t)] = dict(height=round(h, 2), mass=round(m, 1), bare=[round(x, 2) for x in b])
        print("%-22s %.1f mm PCB: %s mm, bare %s g, total %.1f g" % (name, t, s, " + ".join("%.1f" % x for x in b), m))
print("facing-side gap needed (sum of the two bodies + 0.015 x side for bow): J4 over J4 %s; J4s apart, battery wire 3.2 over 1206 1.8 or J4 2.96 over 2.0: %s"
      % (", ".join("%d mm %.2f" % (s, 5.92 + .015 * s) for s in (46, 40, 36, 32)), ", ".join("%d mm %.2f" % (s, 5.0 + .015 * s) for s in (46, 40, 36, 32))))
json.dump(out, open(D + "mass_height.json", "w"), indent=1)
