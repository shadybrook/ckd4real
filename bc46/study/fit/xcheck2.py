import sys
from build123d import import_step
moving = import_step(sys.argv[1])
holes = [(107.75,-107.75),(138.25,-107.75),(107.75,-138.25),(138.25,-138.25)]
rows = []
for s in moving.solids():
    b = s.bounding_box()
    for hx, hy in holes:
        dx = max(b.min.X - hx, 0, hx - b.max.X); dy = max(b.min.Y - hy, 0, hy - b.max.Y)
        rows.append(((dx*dx+dy*dy)**.5, hx, hy, b.min.X, b.min.Y, b.max.X, b.max.Y, b.min.Z, b.max.Z))
rows.sort()
for r in rows[:14]:
    print("box-to-hole-centre %.2f  hole(%.2f,%.2f)  box x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (r[0], r[1], r[2], r[3], r[5], r[4], r[6], r[7], r[8]))
