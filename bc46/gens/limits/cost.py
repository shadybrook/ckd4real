"""Cost per set at 5 and 50 sets (Q5): the method of study/COST_HDI_VS_SPLIT.md with today's fee page and configurator prices.
PUB = read on a JLC page on 23 Dec 2026, EST = interpolated or assumed. Before parts, shipping, duty, X-ray. python3 gens/limits/cost.py"""
import json
J = json.load(open("gens/limits/joints.json"))
SETUP, STENCIL, FEEDER, FIX, PACK, PLACE = 51.12, 16.42, 1.53, 16.42, 0.50, 0.45        # PUB, pcb-assembly-price, updated 22 Oct 2026
def rate(j): return .0016 if j <= 50000 else .0013 if j <= 100000 else .0012              # PUB; whole order at the tier it reaches (EST)
def lin(a, p): (a0, p0), (a1, p1) = p; return p0 + (p1 - p0) * (a - a0) / (a1 - a0)
P5, P25 = ((74 * 70, 126.11), (94 * 72, 128.25)), ((74 * 70, 154.08), (82 * 70, 157.82))
# bare price of 5 panels / 25 panels, two boards on a panel (JLC Standard PCBA needs 70 x 70 mm)
BARE = {"6L 46": (128.25, 164.75, "PUB / PUB"), "6L 40": (lin(82 * 70, P5), 157.82, "EST / PUB"), "6L 36": (126.11, 154.08, "PUB / PUB"),
        "6L 32": (lin(4900, P5), lin(4900, P25), "EST / EST"), "8L 46": (275.24, 319.26, "PUB / PUB")}
LINK = 2.0                                                                               # $ per set: cable, standoffs, screws; COST doc's $10 for 5 (EST)
def fees(tag, n):
    j = J[tag]["joints"] * n
    return SETUP + STENCIL + FEEDER * J[tag]["lines"] + FIX + PACK + PLACE + rate(j) * j
out = {}
print("assembly fees per order: " + "; ".join("%s %d lines, %d joints: 6 boards $%.0f, 50 boards $%.0f" % (t, J[t]["lines"], J[t]["joints"], fees(t, 6), fees(t, 50)) for t in J))
for name, bare, tags in (("A8 all-in-one 46, 8 L", "8L 46", ["aio8L"]), ("A6 all-in-one 46, 6 L", "6L 46", ["aio8L"]), ("B pair 46", "6L 46", ["fc46", "esc46"]),
                         ("C pair 40", "6L 40", ["fc46", "esc46"]), ("D pair 36", "6L 36", ["fc46", "esc46"]), ("E pair 32", "6L 32", ["fc46", "esc46"])):
    r = []
    for i, (n, nb) in enumerate(((5, 6), (50, 50))):
        b = BARE[bare][i] * len(tags); f = sum(fees(t, nb) for t in tags); l = LINK * n if len(tags) == 2 else 0
        r.append((b, f, l, b + f + l, (b + f + l) / n))
    out[name] = r
    print("%-22s bare %-9s | 5 sets: boards $%.0f + assembly $%.0f + link $%.0f = $%.0f, $%.1f a set | 50 sets: $%.0f + $%.0f + $%.0f = $%.0f, $%.1f a set"
          % ((name, BARE[bare][2]) + r[0] + r[1]))
json.dump(out, open("gens/limits/cost.json", "w"), indent=1)
