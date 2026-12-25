"""Round 14 live against its marks (results/live14/PASS_MARKS.md, L3 to L7), from the flight logs. Run: python live14_report.py"""
import json
from pathlib import Path

import numpy as np

C = Path(__file__).resolve().parents[1] / "results" / "closed_loop"; PH = {"confirm": 7, "hold": 5, "survey": 6}
AGAINST = dict(live14_s1="drift_s1", live14_creep="drift_creep", live14_poor="live14_poor_r12", live14_poor_s3="live14_poor_r12", live14_attack="attack_confirm_v15")


def read(p):
    j = json.loads(p.read_text()); z = np.load(p.with_suffix(".npz")); d = {k: z[k] for k in z.files}; e = np.hypot(d["est_x"] - d["true_x"], d["est_y"] - d["true_y"]); gone = np.isin(d["phase"], list(PH.values())); ok = d["pl"] < 15
    s = np.isfinite(d["strip_x"]) if "strip_x" in d else np.zeros(len(e), bool); used = s & d["used"].astype(bool); far = np.hypot(d["strip_x"] - d["true_x"], d["strip_y"] - d["true_y"]) if "strip_x" in d else np.zeros(len(e)); two = np.isin(d["phase"], [5, 6])
    return dict(out=j["outcome"], hmi=int((ok & (e > 15)).sum()), mi=int((e > d["pl"]).sum()), trust=float(ok[gone].mean()), two=(int(ok[two].sum()), int(two.sum())), far=max(j[k]["max_dist"] for k in PH if isinstance(j.get(k), dict) and "max_dist" in j[k]), strips=int(s.sum()), used=int(used.sum()),
                worst=float(far[used].max()) if used.any() else 0.0, worst_all=float(far[s].max()) if s.any() else 0.0, raised=int((d["witness"] >= d["pl"]).sum()) if "witness" in d else 0, err=float(np.median(e[gone])), p99=j.get("navigate_s_p99"), attack=bool(j["attack"]))


def main():
    print("| Flight | Trusted after GNSS loss: round 14 / round 12 | Farthest from the commanded point, m | Median error, m | Strips given / used | Used strips, worst, m | Level raised by witnesses, frames | Hazardous / misleading | 99 % of frames, s |\n|---|---|---|---|---|---|---|---|---|")
    A = {}
    for s, b in AGAINST.items():
        for p in sorted((C / s).glob("*.json")):
            x = read(p); q = C / b / p.name; y = read(q) if q.exists() else None; A[s, p.stem] = (x, y); o = lambda k, f: f.format(x[k]) + " / " + (f.format(y[k]) if y else "-")
            print(f"| {s[7:]} {p.stem} | {o('trust', '{:.1%}')} | {o('far', '{:.1f}')} | {o('err', '{:.1f}')} | {x['strips']} / {x['used']} | {x['worst']:.1f} | {x['raised']} | {x['hmi']} / {x['mi']} | {x['p99'] and round(x['p99'], 2) or '-'} |{'' if x['out'] == 'flown' else ' ' + x['out']}")
    X = [v[0] for v in A.values()]; S = [v for (s, _), v in A.items() if s == "live14_s1"]; H = [(k, v) for k, v in A.items() if k[0] in ("live14_creep", "live14_attack") and v[1]]; share = lambda i: 100 * sum(v[i]["two"][0] for v in S) / max(1, sum(v[i]["two"][1] for v in S)); word = lambda ok: "met" if ok else "MISSED"
    print(f"\n{len(A)} flights with round 14.")
    print(f"- L3: hazardous {sum(x['hmi'] for x in X)}, misleading {sum(x['mi'] for x in X)}: {word(not any(x['hmi'] or x['mi'] for x in X))}")
    if S:
        print(f"- L4: within 15 m in {sum(v[0]['far'] <= 15 and v[0]['out'] == 'flown' for v in S)} of {len(S)}; trusted in hold and survey {share(0):.1f} % against {share(1):.1f} %: {word(all(v[0]['far'] <= 15 and v[0]['out'] == 'flown' for v in S) and share(0) >= share(1) - 1)}")
    print(f"- L5: {sum(x['used'] for x in X)} strips used, worst {max(x['worst'] for x in X):.1f} m from the truth; all {sum(x['strips'] for x in X)} given: worst {max(x['worst_all'] for x in X):.1f} m: {word(max(x['worst'] for x in X) <= 10)}")
    if H:
        w = max(v[0]["far"] - v[1]["far"] for _, v in H); print(f"- L6: largest increase of the farthest distance {w:+.1f} m over {len(H)} flights: {word(w <= 2)}")
    P = [x["p99"] for x in X if x["p99"]]
    if P:
        print(f"- L7: 99 % of frames within {max(P):.2f} s in the slowest of {len(P)} flights: {word(max(P) < 0.5)}")


if __name__ == "__main__":
    main()
