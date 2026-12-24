"""Every spot where a 0.35/0.20 via of <net> is legal, at 0.025 mm (tools/nego.c works at 0.05 mm and misses slivers).
    python3 tools/legal_sites.py <nego input> <net> x1 y1 x2 y2      # '.' legal, 'm' legal once a movable track goes, ' ' no
"""
import math, re, sys
L = [l.split() for l in open(sys.argv[1])]; net = sys.argv[2]; X1, Y1, X2, Y2 = map(float, sys.argv[3:7])
nm = {l[1]: l[2] for l in L if l and l[0] == "N"}
PW = re.compile(r"^(VBAT|V5$|E\d_PH_|LDO_IN|BUCK_SW|VBUS)"); R, H, HC = .175, .1, .25


def sd(px, py, a, b, c, d):
    dx, dy = c - a, d - b; q = dx * dx + dy * dy; t = 0 if q == 0 else max(0, min(1, ((px - a) * dx + (py - b) * dy) / q))
    return math.hypot(px - a - t * dx, py - b - t * dy)


def pd(x, y, P):
    ins = False; best = 9
    for (a, b), (c, d) in zip(P, P[1:] + P[:1]):
        best = min(best, sd(x, y, a, b, c, d))
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            ins = not ins
    return -best if ins else best


IT = []
for l in L:
    if not l or l[0] not in "SVPH":
        continue
    if l[0] == "S": v = list(map(float, l[3:8])); bb = (min(v[1], v[3]), min(v[2], v[4]), max(v[1], v[3]), max(v[2], v[4]))
    elif l[0] == "V": v = list(map(float, l[2:6])); bb = (v[0], v[1], v[0], v[1])
    elif l[0] == "H": v = list(map(float, l[2:5])); bb = (v[0], v[1], v[0], v[1])
    else:
        q = list(map(float, l[6:])); v = list(zip(q[::2], q[1::2])); bb = (min(q[::2]), min(q[1::2]), max(q[::2]), max(q[1::2]))
    if bb[0] < X2 + 1 and bb[2] > X1 - 1 and bb[1] < Y2 + 1 and bb[3] > Y1 - 1:
        IT.append((l, v, nm.get(l[1], "")))


def why(x, y):
    mv = set()
    for l, v, n in IT:
        same = n == net; c = .15 if PW.match(n) else .10
        if l[0] == "S":
            if not same and sd(x, y, *v[1:]) < v[0] / 2 + max(R + c, H + HC) - 1e-6:
                if l[8] == "1": return n + " track"
                mv.add(n)
        elif l[0] == "V":
            d = math.hypot(x - v[0], y - v[1])
            if d < (v[3] / 2 + H + HC if same else max(v[2] / 2 + max(R + c, H + HC), v[3] / 2 + HC + R)) - 1e-6:
                if l[6] == "1": return n + " via"
                mv.add(n)
        elif l[0] == "H":
            if math.hypot(x - v[0], y - v[1]) < v[2] / 2 + HC + R: return n + " hole"
        elif l[3] in "03":
            if pd(x, y, v) < (R + .02 if same else .35 if l[3] == "0" else 0): return n + " pad"
        elif l[3] == "1" and not same and PW.match(n) and pd(x, y, v) < .35: return n + " zone"
    return mv


ny, nx = int((Y2 - Y1) / .025 + 1.5), int((X2 - X1) / .025 + 1.5); ok = []
for j in range(ny):
    row = ""
    for i in range(nx):
        w = why(X1 + i * .025, Y1 + j * .025); row += " " if isinstance(w, str) else "m" if w else "."
        if not isinstance(w, str): ok.append((round(X1 + i * .025, 3), round(Y1 + j * .025, 3), sorted(w)))
    print("%6.3f |%s|" % (Y1 + j * .025, row))
print(len(ok), "sites")
