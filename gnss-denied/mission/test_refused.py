"""When PX4's position is set once: the rule on made-up courses, then on every stored mission. python test_refused.py"""
import sys
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[1]; sys.path.insert(0, str(ROOT / "mission")); import fly                      # noqa: E402
from flight import ALERT_M, RESET_M, RESET_S                                     # noqa: E402


def fires(t, pl, apart):
    """As flight.frame uses it: RESET_S of unbroken trust and RESET_M apart. After a firing the two agree."""
    r, good, out, allow = fly.Refused(), None, [], False
    for a, p, d in zip(t, pl, apart):
        good = None if p >= ALERT_M else a if good is None else good
        if allow and good is not None and a - good >= RESET_S and d >= RESET_M:
            out.append(float(a)); d = 0.0
        allow = r.step(a, p < ALERT_M, d)
    return out


t = np.arange(0, 600, 0.5); dark = (t > 100) & (t < 400); pl = np.where(dark, 40.0, 10.0); F = np.full
assert fires(t, pl, np.where(t > 100, 19.0, 1.0))[0] == 410.0                    # PX4 refuses: set once, after 10 s of trust
assert not fires(t, pl, np.where(t > 100, 9.0, 1.0))                             # near enough for PX4 to follow by itself
assert not fires(t, pl, np.where(t > 100, 80.0, 1.0))                            # further than it can have drifted in 300 s: our own position is the suspect
assert not fires(t, F(len(t), 10.0), np.where(t > 100, 19.0, 1.0))               # no gap before: a jump of ours while trusted is never forced on PX4
assert not fires(t, np.where((t % 8) < 1, 40.0, pl), np.where(t > 100, 19.0, 1.0))      # trust that breaks every 8 s
n = 0
for p in sorted((ROOT / "results/mission/trial").rglob("*.npz")):
    z = np.load(p); t, d = z["t"], np.hypot(z["est_x"] - z["px4_x"], z["est_y"] - z["px4_y"]); off = np.hypot(z["true_x"] - z["px4_x"], z["true_y"] - z["px4_y"]); e = np.hypot(z["est_x"] - z["true_x"], z["est_y"] - z["true_y"])
    if '"way": "B"' not in p.with_suffix(".json").read_text(): continue
    n += 1; W = fires(t, z["pl"], np.nan_to_num(d))
    if W:
        i = int(np.searchsorted(t, W[0])); print(f"{p.parent.name}/{p.stem}: would be set at {W[0]:.0f} s, PX4 {off[i]:.1f} m off the truth, ours {e[i]:.1f}"); assert e[i] < off[i] - 5
print("rule holds on made-up courses and on", n, "stored missions")
