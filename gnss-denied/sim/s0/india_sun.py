"""Real photo pairs of Indian places: what the sun, the viewing angle, the season and the age of the map photo cost the first matcher.
Uses the stored patches of india_places.py and the sun and view angles in the photos' own metadata. No new matching. Marks: results/india_sets/SUN_SEASON.md.
NON-COMMERCIAL pictures (Functional Map of the World): not for the iDEX entry.

python india_sun.py practice | final"""
import datetime as dt, gzip, json, math, sys
from pathlib import Path
import numpy as np
import india_places as P

OUT = Path(__file__).resolve().parents[2] / "results" / "india_sets"


def shadow(a):
    """Where the tip of the shadow of a thing 1 m tall falls, east and north, in metres."""
    z = math.radians(a["sun_azimuth_dbl"]); return -np.array([math.sin(z), math.cos(z)]) / math.tan(math.radians(a["sun_elevation_dbl"]))


def view(a):
    z = math.radians(a["target_azimuth_dbl"]); return math.tan(math.radians(a["off_nadir_angle_dbl"])) * np.array([math.sin(z), math.cos(z)])


def rows(which):
    X = []
    for r in json.load(gzip.open(OUT / f"places_{which}.json.gz")):
        if not r["patches"]:
            continue
        J = [json.loads(q.read_text()) for _, q in P.sets.fmow(r) if q.suffix == ".json"]; d = [a["timestamp"][:10] for a in J]; assert d == list(r["dates"])
        d = [dt.date.fromisoformat(x) for x in d]; g = abs(d[0].timetuple().tm_yday - d[1].timetuple().tm_yday); j = P.judge(r)
        X.append(dict(ground=r["ground"], n=len(j["ok"]), ok=int(j["ok"].sum()), wrong=int((j["ok"] & (j["d"] >= 10)).sum()), sun=float(np.hypot(*(shadow(J[0]) - shadow(J[1])))),
                      lean=float(np.hypot(*(view(J[0]) - view(J[1])))), season=min(g, 365 - g), age=(d[1] - d[0]).days / 365.25, low=min(a["sun_elevation_dbl"] for a in J)))
    return X


def fit(X, cols, idx=None):
    """Straight-line fit of the log odds of a patch being accepted, one constant per kind of ground. Returns the slopes and the share explained."""
    X = X if idx is None else [X[i] for i in idx]; g = sorted({x["ground"] for x in X}); y = np.array([math.log((x["ok"] + .5) / (x["n"] - x["ok"] + .5)) for x in X])
    A = np.array([[x[c] / (90 if c == "season" else 1) for c in cols] + [float(x["ground"] == h) for h in g] for x in X]); b = np.linalg.lstsq(A, y, rcond=None)[0]
    return b[:len(cols)], 1 - ((y - A @ b) ** 2).sum() / ((y - y.mean()) ** 2).sum()


def main(which):
    X = rows(which); C = ["sun", "lean", "season", "age"]; print(f"# Sun, view, season and age: {which} places\n\n**Non-commercial pictures. Not for the iDEX entry.** {len(X)} places, lowest sun in any photo {min(x['low'] for x in X):.0f} deg.\n")
    print("| | Places | Patches accepted, mean of the places | At a wrong place |\n|---|---|---|---|")
    names = dict(sun="Shadows apart, m per m of height", season="Days apart in the year", age="Years apart", lean="Lean apart, m per m of height")
    for k, e in (("sun", (0, .25, .5, 1, 9)), ("season", (0, 30, 60, 90, 184)), ("age", (0, 1, 2, 4, 20)), ("lean", (0, .25, .5, 1, 9))):
        for a, b in zip(e, e[1:]):
            q = [x for x in X if a <= x[k] < b]
            if q:
                print(f"| {names[k]}: {a} to {b} | {len(q)} | {100 * np.mean([x['ok'] / x['n'] for x in q]):.0f} % | {sum(x['wrong'] for x in q)} of {sum(x['ok'] for x in q)} |")
    s, r2 = fit(X, C); rng = np.random.default_rng(1); B = np.array([fit(X, C, rng.integers(0, len(X), len(X)))[0] for _ in range(4000)]); lo, hi = np.percentile(B, [2.5, 97.5], axis=0)
    print("\n| Cause, all four fitted together | Slope of the log odds | 95 % of redrawn sets | Share explained without it |\n|---|---|---|---|")
    for i, c in enumerate(C):
        print(f"| {names[c]}{' (per 90)' if c == 'season' else ''} | {s[i]:.2f} | {lo[i]:.2f} to {hi[i]:.2f} | {fit(X, [d for d in C if d != c])[1]:.2f} (with all {r2:.2f}) |")
    m = lambda q: np.mean([x["ok"] / x["n"] for x in q]); a, b = m([x for x in X if x["sun"] < .5]), m([x for x in X if x["sun"] >= .5])
    print(f"\nShadows less than 0.5 apart {100 * a:.1f} %, more {100 * b:.1f} %: {a / b:.2f} times.")


if __name__ == "__main__":
    main(sys.argv[1])
