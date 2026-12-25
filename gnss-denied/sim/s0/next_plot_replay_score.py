"""Q0 to Q2 of results/next_plot/PASS_MARKS.md from the replay's files. Usage: python next_plot_replay_score.py FILE [FILE ...]"""
import json
import sys
from pathlib import Path

R = [r for f in sys.argv[1:] for r in json.loads(Path(f).read_text())]; S = list(dict.fromkeys(r["site"] for r in R)); W = ("no fault", "today", "told")
pick = lambda s, w: [r for r in R if r["who"] == w and s in (r["site"], "all")]
tot = lambda q, k: sum(r[k] for r in q)
pct = lambda q, k="available": 100 * tot(q, k) / max(tot(q, "frames"), 1)
print(f"{len(S)} sites, {len(R):,} runs, not settled {sum(not r['settled'] for r in R)}\n")
print("| Site | no fault: trusted, replay / stored | not told: hazardous (runs) | misleading (runs) | wrong matches | trusted | told: hazardous | misleading | wrong matches | trusted |\n|" + "---|" * 10)
for s in [*S, "all"]:
    n, a, b = (pick(s, w) for w in W); runs = lambda q, k: sum(r[k] > 0 for r in q)
    print(f"| {s} | {pct(n):.1f} / {pct(n, 'stored_available'):.1f} % | {tot(a, 'hmi'):,} ({runs(a, 'hmi')}) | {tot(a, 'mi'):,} ({runs(a, 'mi')}) | {tot(a, 'wrong'):,} | {pct(a):.1f} % | {tot(b, 'hmi')} | {tot(b, 'mi')} | {tot(b, 'wrong'):,} | {pct(b):.1f} % |")
d = max(abs(pct(pick(s, "no fault")) - pct(pick(s, "no fault"), "stored_available")) for s in S); t = pick("all", "told")
print(f"\nQ0 {'met' if d <= 0.5 else 'MISSED'}: largest difference {d:.2f} points. Q1 {'met' if tot(t, 'hmi') + tot(t, 'mi') == 0 else 'MISSED'}: {tot(t, 'hmi')} hazardous, {tot(t, 'mi')} misleading in {len(t):,} runs, {tot(t, 'frames'):,} outputs.")
