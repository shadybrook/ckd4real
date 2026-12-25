"""Every world in which a version of the obstacle layer has failed, flown again with today's code. The list only grows: ../results/regressions/obstacles.json
Usage: python regress.py [--workers 4]                             flies them all, says which still fail
       python regress.py add FILE.json KIND WHERE                  takes the failures of a saved run (moving_test.py --save) into the list"""
import json
import sys
from multiprocessing import Pool
from pathlib import Path

import moving_test

LIST = Path(__file__).resolve().parents[1] / "results/regressions/obstacles.json"


def main():
    L = json.loads(LIST.read_text()) if LIST.exists() else []
    if sys.argv[1:2] == ["add"]:
        f, kind, where = sys.argv[2:5]; have = {(q["kind"], q["world"]) for q in L}; new = [dict(kind=kind, world=r["seed"], failed=where) for r in json.load(open(f)) if r["hit"] and (kind, r["seed"]) not in have]
        LIST.write_text(json.dumps(L + new, indent=0) + "\n"); return print(len(new), "added,", len(L + new), "in the list")
    with Pool(int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4) as pool:
        R = pool.map(moving_test.one, [(q["kind"], q["world"], True) for q in L], chunksize=1)
    print("| World | Kind | Failed first in | Now | Least room |\n|---|---|---|---|---|")
    for q, r in zip(L, R):
        print(f"| {q['world']} | {q['kind']} | {q['failed']} | {'**HIT**' if r['hit'] else 'arrived' if r['done'] else 'stopped'} | {r['near'] - moving_test.sim.RADIUS:.2f} m |")
    print(f"\n{sum(r['hit'] for r in R)} of {len(L)} still fail")


if __name__ == "__main__":
    main()
