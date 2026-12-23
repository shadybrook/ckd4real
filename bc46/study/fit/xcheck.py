import json, sys
from build123d import import_step, Solid
fit = json.load(open(sys.argv[1]))
fixed = import_step(sys.argv[2]); moving = import_step(sys.argv[3])
fs = fixed.solids(); ms = moving.solids()
holes = [(107.75,-107.75),(138.25,-107.75),(107.75,-138.25),(138.25,-138.25)]
zero = [p for p in fit["pairs"] if p["distance_mm"] == 0]
print("zero pairs", len(zero), "moving solids", len(ms))
for p in zero[:42]:
    x, y, z = p["closest_mm"][0]
    d = min(((x-a)**2+(y-b)**2)**.5 for a, b in holes)
    print("%-55s pt=(%.2f,%.2f,%.2f) xy-dist-to-hole-centre=%.2f" % (p["moving"][-55:], x, y, z, d))
