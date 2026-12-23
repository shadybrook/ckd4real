"""Proxy of the VD4 flight-stack hardware around BC46's four 30.5 mm M3 holes, for the plugin's fit check.

    $PE_RUNTIME/bin/python stack_proxy.py <out.step> <diameter mm>

One vertical cylinder per hole, through the whole stack (z -25..+25 mm), in KiCad's STEP coordinates
(board top-left at x=100, y=-100; y negated). The diameter stands for whatever sits around the screw on
either face: a hex standoff (5.5 mm across flats, 6.35 across corners), an M3 nut, or a soft-mount grommet
(about 7 mm). Source of the hole positions: gens/*/cad/netlist.json board.holes (7.75 / 38.25 mm).
"""
import sys

from build123d import Cylinder, Location, Compound, export_step

out, dia = sys.argv[1], float(sys.argv[2])
holes = [(7.75, 7.75), (38.25, 7.75), (7.75, 38.25), (38.25, 38.25)]
solids = [Location((100 + x, -(100 + y), 0)) * Cylinder(dia / 2, 50) for x, y in holes]
export_step(Compound(children=solids), out)
print("wrote %s: 4 cylinders, %.2f mm" % (out, dia))
