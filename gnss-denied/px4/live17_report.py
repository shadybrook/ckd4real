"""Round 17 live against its marks (results/live17/PASS_MARKS.md, V1 to V4), from the flight logs. Run: python live17_report.py [live19]"""
import json
import sys
from pathlib import Path

import numpy as np

C = Path(__file__).resolve().parents[1] / "results" / "closed_loop"; GONE = (5, 6, 7)      # phases hold, survey, confirm


def read(p):
    j = json.loads(p.read_text()); z = np.load(p.with_suffix(".npz")); d = {k: z[k] for k in z.files}; e = np.hypot(d["est_x"] - d["true_x"], d["est_y"] - d["true_y"]); ok = d["pl"] < 15.0; g = np.isin(d["phase"], GONE); two = np.isin(d["phase"], (5, 6)); up = lambda k: int((d[k] >= d["pl"]).sum()) if k in d else 0
    return dict(out=j["outcome"], hmi=int((ok & (e > 15)).sum()), mi=int((e > d["pl"]).sum()), trust=float(ok[g].mean()), two=(int(ok[two].sum()), int(two.sum())), far=max(j[k]["max_dist"] for k in ("confirm", "hold", "survey") if isinstance(j.get(k), dict) and "max_dist" in j[k]),
                sent=j["fixes_sent"], creep=up("creep"), memory=up("memory"), p99=j.get("navigate_s_p99"), gap=float(np.diff(d["t"].astype(float)).max()))


SET = sys.argv[1] if len(sys.argv) > 1 and __name__ == "__main__" else "live17"


def main():
    word = lambda ok: "met" if ok else "MISSED"; A = {}
    print("| Flight | Trusted after GNSS loss | Hazardous / misleading | Farthest from the commanded point, m | Positions sent to PX4 | Level set by creep / memory test, frames | 99 % of frames, s |\n|---|---|---|---|---|---|---|")
    for s, b in ((f"{SET}_s1", "live14_s1"), (f"{SET}_fooled", f"{SET}_fooled_r12")):
        for p in sorted((C / s).glob("*.json")):
            x, q = read(p), C / b / p.name; y = read(q) if q.exists() else None; A[s, p.stem] = x, y; o = lambda f: f(x) + " (" + (f(y) if y else "-") + ")"
            print(f"| {s[7:]} {p.stem} | {o(lambda v: format(v['trust'], '.1%'))} | {o(lambda v: str(v['hmi']) + ' / ' + str(v['mi']))} | {o(lambda v: format(v['far'], '.1f'))} | {o(lambda v: str(v['sent']))} | {x['creep']} / {x['memory']} | {x['p99']:.2f} |")
    print("\nIn brackets: the compared flight (s1: live14_s1, round 15; fooled: round 12).")
    S, F = [v for (s, _), v in A.items() if s == f"{SET}_s1"], [v for (s, _), v in A.items() if s == f"{SET}_fooled" and v[1]]; share = lambda i: 100 * sum(v[i]["two"][0] for v in S) / sum(v[i]["two"][1] for v in S)
    if S:
        print(f"- V1: {len(S)} flights without attack: hazardous {sum(v[0]['hmi'] for v in S)}, misleading {sum(v[0]['mi'] for v in S)}: {word(not any(v[0]['hmi'] or v[0]['mi'] for v in S))}")
        print(f"- V2: within 15 m in {sum(v[0]['far'] <= 15 and v[0]['out'] == 'flown' for v in S)} of {len(S)}; trusted in hold and survey {share(0):.1f} % against {share(1):.1f} %: {word(all(v[0]['far'] <= 15 and v[0]['out'] == 'flown' for v in S) and share(0) >= share(1) - 1)}")
    if F:
        a, b = sum(v[0]["hmi"] for v in F), sum(v[1]["hmi"] for v in F)
        print(f"- V3: {len(F)} pairs under the creep: hazardous, round 17 {a}, round 12 {b}: " + ("the attack fooled neither, proves nothing" if a == b == 0 else word(2 * a <= b and all(v[0]["hmi"] <= v[1]["hmi"] for v in F))))
    P = [v[0]["p99"] for v in A.values() if v[0]["p99"]]
    if P:
        print(f"- V4: 99 % of frames within {max(P):.2f} s in the slowest flight: {word(max(P) < 0.5)}; largest gap between frames {max(v[0]['gap'] for v in A.values()):.2f} s (over 2.5 s a flight does not count)")


if __name__ == "__main__":
    main()
