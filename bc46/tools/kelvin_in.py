"""Router input for the sense line: KiCad gives a via in a pad the pad's net on load, so the tap via gets VBAT_SNS here. 23 Dec 2026.
    python3 tools/kelvin_in.py <in.txt> X,Y [--pours]       # in place, after tools/nego_extract.py; tools/kelvin.py has the whole flow"""
import sys
f = sys.argv[1]; x, y = map(float, sys.argv[2].split(",")); L = open(f).read().split("\n")
sid = [l.split()[1] for l in L if l.startswith("N ") and l.split()[2] == "VBAT_SNS"][0]; n = 0
for i, l in enumerate(L):
    w = l.split()
    if w and w[0] == "V" and abs(float(w[2]) - x) < .02 and abs(float(w[3]) - y) < .02:
        w[1] = sid; w[-2] = "1"; w[-1] = "1"; L[i] = " ".join(w); n += 1
    if w and w[0] == "N" and w[1] == sid: w[-2] = "1"; w[-1] = "2"; L[i] = " ".join(w)      # to route, 2 islands
# The field vias round the tap are VBAT too: no net-to-net rule applies, only the fab's 0.10 mm gap. The router keeps 0.15 mm to VBAT, so they
# go in 0.10 mm smaller. Only within 4.5 mm of the tap and only VBAT vias; KiCad's DRC judges every other net as always.
vb = [l.split()[1] for l in L if l.startswith("N ") and l.split()[2] == "VBAT"][0]; m = 0
for i, l in enumerate(L):
    w = l.split()
    if w and w[0] == "V" and w[1] == vb and (float(w[2]) - x) ** 2 + (float(w[3]) - y) ** 2 < 4.5 ** 2:
        w[4] = "%.4f" % (float(w[4]) - .1); w[5] = "%.4f" % (float(w[5]) - .1); L[i] = " ".join(w); m += 1
if "--pours" in sys.argv:                # may cross the VBAT pours of the outer layers: tools/kelvin.py done cuts the slot. Only when no other net is routed.
    L = [l for l in L if not (l.startswith("P %s " % vb) and l.split()[3] == "1")]
assert n == 1, n; open(f, "w").write("\n".join(L)); print("tap via handed to VBAT_SNS, %d field vias" % m)
