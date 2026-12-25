"""The start as evidence live against its marks (results/live18/PASS_MARKS.md, W1 to W4), from the flight logs. Run: python live18_report.py"""
import numpy as np

from live17_report import C, read


def main():
    word = lambda ok: "met" if ok else "MISSED"; A = {}
    print("| Flight | Trusted after GNSS loss | Hazardous / misleading | Farthest from the commanded point, m | Positions sent to PX4 | Level set by the start, frames | 99 % of frames, s |\n|---|---|---|---|---|---|---|")
    for s, b in (("live18_s1", "live17_s1"), ("live18_stuck", "live18_stuck_r17")):
        for p in sorted((C / s).glob("*.json")):
            x, q = read(p), C / b / p.name; y = read(q) if q.exists() else None; A[s, p.stem] = x, y; o = lambda f: f(x) + " (" + (f(y) if y else "-") + ")"
            with np.load(p.with_suffix(".npz")) as z:
                n = int((z["start"] >= z["pl"]).sum())
            print(f"| {s[7:]} {p.stem} | {o(lambda v: format(v['trust'], '.1%'))} | {o(lambda v: str(v['hmi']) + ' / ' + str(v['mi']))} | {o(lambda v: format(v['far'], '.1f'))} | {o(lambda v: str(v['sent']))} | {n} | {x['p99']:.2f} |")
    print("\nIn brackets: the same flight with round 17.")
    S, F = [v for (s, _), v in A.items() if s == "live18_s1"], {n: v for (s, n), v in A.items() if s == "live18_stuck" and v[1]}; share = lambda i: 100 * sum(v[i]["two"][0] for v in S) / sum(v[i]["two"][1] for v in S)
    if S:
        fine = all(v[0]["far"] <= 15 and v[0]["out"] == "flown" for v in S)
        print(f"- W1: {len(S)} flights without attack: hazardous {sum(v[0]['hmi'] for v in S)}, misleading {sum(v[0]['mi'] for v in S)}: {word(not any(v[0]['hmi'] or v[0]['mi'] for v in S))}")
        print(f"- W2: within 15 m in {sum(v[0]['far'] <= 15 and v[0]['out'] == 'flown' for v in S)} of {len(S)}; trusted in hold and survey {share(0):.1f} % against {share(1):.1f} %: {word(fine and share(0) >= share(1) - 1)}")
    for tag in ("30m_225s", "20m_300s"):
        v = [x for n, x in F.items() if n.endswith(tag)]
        if v:
            print(f"- {tag}: {len(v)} pairs: hazardous {sum(x[0]['hmi'] for x in v)} against {sum(x[1]['hmi'] for x in v)}, misleading {sum(x[0]['mi'] for x in v)} against {sum(x[1]['mi'] for x in v)}; round 17 fooled in {sum(x[1]['hmi'] > 0 for x in v)}, the third try in {sum(x[0]['hmi'] > 0 for x in v)}")
    if F:
        a, b = (sum(v[i]["hmi"] for v in F.values()) for i in (0, 1)); print(f"- W3: {len(F)} pairs: hazardous {a} against {b}: " + ("round 17 was not fooled, proves nothing" if b == 0 else word(2 * a <= b and all(v[0]["hmi"] <= v[1]["hmi"] for v in F.values()))))
    P = [v[0]["p99"] for v in A.values() if v[0]["p99"]]
    if P:
        print(f"- W4: 99 % of frames within {max(P):.2f} s in the slowest flight: {word(max(P) < 0.5)}; largest gap between frames {max(x['gap'] for v in A.values() for x in v if x):.2f} s (over 2.5 s a flight does not count)")


if __name__ == "__main__":
    main()
