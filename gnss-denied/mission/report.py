"""Table of flown missions. Usage: python report.py FOLDER ..."""
import json
import sys
from pathlib import Path

WAY = dict(A="A, motion sensing only", B="B, with map matching", D="D, GNSS")

if __name__ == "__main__":
    print("| Mission | Flies on | Outcome | Farthest from the route, m | Landed off the point, m | Turns right | Area seen | Our position trusted | Hazardous / misleading | Largest error of PX4, m | At touch-down: sideways, down, tilt |\n|" + "---|" * 11)
    for d in map(Path, sys.argv[1:]):
        for p in sorted(d.glob("*.json")):
            m = json.loads(p.read_text())
            if "all" not in m:
                print(f"| {d.name}/{p.stem} | {WAY.get(p.stem[0], p.stem)} | {m['outcome'][:120]} |" + " - |" * 8); continue
            a, t, l = m["all"], m.get("turns", []), m.get("landing")
            print(f"| {d.name}/{p.stem} | {WAY.get(m['way'])} | {m['outcome'] if not m.get('disarmed') else 'landed'} | {m.get('far_m', float('nan')):.1f} | " + (f"{l['off_m']:.1f}" if l else "-") + f" | {sum(bool(q['right']) for q in t)} of {len(t)} | {100 * m.get('seen', float('nan')):.0f} % | {100 * a['trusted']:.0f} % | {a['hazardous']} / {a['misleading']} | {a['px4_error_max']:.1f} | " + (f"{l['sideways_mps']:.2f} m/s, {l['down_mps']:.2f} m/s, {l['tilt_deg']:.1f} deg" if l else "-") + " |")
