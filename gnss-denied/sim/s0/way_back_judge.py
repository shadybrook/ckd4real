"""The marks V1 to V7 of results/recovery/THIRD.md from the files of recover_sim.py (V8: india_lost.py score). Usage: python way_back_judge.py [folder]"""
import json
import sys
from pathlib import Path

D = Path(sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parents[2] / "results/recovery/third")
read = lambda n: json.loads((D / f"{n}.json").read_text()) if (D / f"{n}.json").exists() else []; S = lambda R, q: sum(r[q] for r in R)

R = read("lost")
if R:
    F = [s for r in R for s in r["strips"]]; G = [r for r in R if r["good_total_m"] >= 1500]; back = lambda r: bool(r["trusted"]) and r["trusted"]["good_m"] <= 1500; H = [r for r in G if r["site"] != "idaho_conifer"]
    print(f"V1 {len(R)} losses, {S(R, 'frames')} outputs: hazardous {S(R, 'hmi')}, misleading {S(R, 'mi')}: {'met' if not S(R, 'hmi') + S(R, 'mi') else 'MISSED'}")
    print(f"V2 found in {sum(bool(r['strips']) for r in R)}, largest error {max((s[1] for s in F), default=0)} m: {'met' if all(s[1] <= 10 for s in F) else 'MISSED'}; single strips over the limit {sum(len(r['won']) for r in R)}, of these over 10 m off {sum(w[1] > 10 for r in R for w in r['won'])}")
    print(f"V3 trusted again within 1.5 km of good ground: {sum(map(back, H))} of {len(H)}: {'met' if sum(map(back, H)) >= 0.9 * len(H) else 'MISSED'}; with idaho_conifer {sum(map(back, G))} of {len(G)}; m of good ground {sorted(r['trusted']['good_m'] for r in H if back(r))}; not: {[(r['site'], r['loop'], r['trusted'] and r['trusted']['good_m'], r['end_error']) for r in H if not back(r)]}")
R = read("offmap")
if R:
    n = sum(len(r["strips"]) for r in R); print(f"V4 wrong map, {len(R)} flights: found {n}, trusted outputs {S(R, 'available')}, single strips over the limit {sum(len(r['won']) for r in R)} of {S(R, 'decided')}: {'met' if not n + S(R, 'available') else 'MISSED'}")
R = read("attack")
if R:
    bad = False
    for k in dict.fromkeys(r["attack"] for r in R):
        a, b = ([r for r in R if r["attack"] == k and r["form"] == f] for f in ("none", "found")); assert len(a) == len(b); bad |= S(b, "hmi") > S(a, "hmi"); print(f"V7 {k:<16} {len(a)} flights, without / with: hazardous {S(a, 'hmi')} / {S(b, 'hmi')}, misleading {S(a, 'mi')} / {S(b, 'mi')}, trusted outputs {S(a, 'available')} / {S(b, 'available')}")
    print("V7", "MISSED" if bad else "met")
