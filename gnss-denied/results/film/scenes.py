"""Numbers of the five film scenes, read from the flight logs (results/film/SCENES.md). Usage: python scenes.py"""
import ast
import json
from pathlib import Path

import numpy as np

R = Path(__file__).resolve().parents[1]


def flight(p):
    j = json.loads((R / f"{p}.json").read_text()); z = np.load(R / f"{p}.npz", allow_pickle=True); s = j["survey"]; s = ast.literal_eval(s) if isinstance(s, str) else s
    e = np.hypot(z["est_x"].astype(float) - z["true_x"].astype(float), z["est_y"].astype(float) - z["true_y"].astype(float)); ok = z["pl"].astype(float) < 15
    return j, s["max_dist"], f"off the route at most {s['max_dist']:.1f} m over {s['seconds']:.0f} s; {j['outcome']}; position known (level under 15 m) {100 * ok.mean():.0f} % of the time, hazardous {int((ok & (e > 15)).sum())}; {j['site']} seed {j['seed']}, VIO error {j['vio_bias']} m/s, wind {j['wind_mps']:.1f} m/s"


for title, *P in (("Same flight, with and without us", "closed_loop/drift_s1/garden_city_4", "closed_loop/s1_confirm_control/garden_city_4"), ("The slow lie", "closed_loop/creep/kelso_mixed_survey_36m_120s", "closed_loop/creep_v14/kelso_mixed_survey_36m_120s"),
                  ("Standing still in drift", "closed_loop/drift_bias20/kelso_mixed_1", "closed_loop/lock_bias20_off/kelso_mixed_1")):
    print(title); [print("  ", p, "|", flight(p)[2]) for p in P]
A, B = (R / "closed_loop" / d for d in ("random_sites_lock", "random_sites")); names = sorted(p.stem for p in A.glob("*.json") if (B / p.name).exists() and p.with_suffix(".npz").exists()); pairs = [(n, flight(f"closed_loop/random_sites/{n}")[1], flight(f"closed_loop/random_sites_lock/{n}")[1]) for n in names]
print("24 places, one version apart\n  ", len(pairs), "flights in both folders; worst", max((b, n) for n, b, a in pairs), "->", max((a, n) for n, b, a in pairs), "| median", round(float(np.median([b for _, b, _ in pairs])), 1), "->", round(float(np.median([a for *_, a in pairs])), 1), "| worse after:", [n for n, b, a in pairs if a > b + 1])
