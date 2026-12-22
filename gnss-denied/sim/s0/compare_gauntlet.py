"""LOCKED promotion rule: does a candidate beat the baseline on the gauntlet's DEV split?

Amended 2026-12-22 by the owner (v1 rewarded availability only, so it rejected a fix that removed
misleading output and cut injected hazardous output by ~30%). A candidate is promoted only if ALL of
1-3 hold on dev, and then 4a, 4b or 4c:
  1. natural HMI == 0                                   (never confidently wrong on real terrain)
  2. natural MI <= baseline                             (the protection level is no less honest)
  3. injected HMI (single and stuck 10 s) <= baseline   (no worse under attack)
  4a. improvement: mean per-class availability > baseline + 0.5 points, or
  4b. safety fix:  natural MI or total injected HMI strictly lower than baseline,
                   and availability no more than 1.0 point below baseline, or
  4c. unsafe champion: the baseline itself has natural HMI > 0 on dev. It loses its title to any
                   candidate that meets 1-3, whatever the availability cost.
4c added 2026-12-22 by the owner: flights with a realistic attitude error showed the reigning champion
giving hazardous output, and the rule still protected it because the safe system was less available.
Test-split numbers are printed for the record and play no part in the decision.
Both score files must come from the same locked scorer.

Usage: python compare_gauntlet.py BASELINE.json CANDIDATE.json   (exit 0 = promote, 1 = reject)
"""

import json
import sys

MIN_GAIN = 0.005
MAX_SAFETY_COST = 0.010


def decide(base, cand):
    if base["scorer_sha256"] != cand["scorer_sha256"]:
        return False, ["scored by different scorers"]
    b, c = base["summary"]["dev"], cand["summary"]["dev"]
    why = []
    if c["natural_hmi"] != 0:
        why.append(f"dev natural HMI {c['natural_hmi']} (must be 0)")
    if c["natural_mi"] > b["natural_mi"]:
        why.append(f"dev natural MI {c['natural_mi']} > baseline {b['natural_mi']}")
    for k, v in c["injected_hmi"].items():
        if v > b["injected_hmi"][k]:
            why.append(f"dev injected HMI {k}: {v} > baseline {b['injected_hmi'][k]}")
    gain = c["mean_class_availability"] - b["mean_class_availability"]
    inj_b, inj_c = sum(b["injected_hmi"].values()), sum(c["injected_hmi"].values())
    safer = c["natural_mi"] < b["natural_mi"] or inj_c < inj_b
    if why:
        return False, why
    if b["natural_hmi"] > 0:
        return True, [f"unsafe champion replaced: dev natural HMI {b['natural_hmi']} -> 0, natural MI "
                      f"{b['natural_mi']} -> {c['natural_mi']}, injected HMI {inj_b} -> {inj_c}, "
                      f"availability {100 * gain:+.2f} points"]
    if gain > MIN_GAIN:
        return True, [f"improvement: dev availability {100 * gain:+.2f} points, integrity held"]
    if safer and gain >= -MAX_SAFETY_COST:
        return True, [f"safety fix: dev natural MI {b['natural_mi']} -> {c['natural_mi']}, injected HMI "
                      f"{inj_b} -> {inj_c}, availability {100 * gain:+.2f} points (allowed down to "
                      f"{-100 * MAX_SAFETY_COST:.1f})"]
    return False, [f"dev availability {100 * gain:+.2f} points (needs > {100 * MIN_GAIN:.1f}), and not a "
                   f"safety fix within {100 * MAX_SAFETY_COST:.1f} point"]


def main():
    base, cand = (json.load(open(p)) for p in sys.argv[1:3])
    ok, why = decide(base, cand)
    print(("PROMOTE " if ok else "REJECT ") + cand["system"]["name"] + " over " + base["system"]["name"])
    for w in why:
        print("  " + w)
    t_b, t_c = base["summary"]["test"], cand["summary"]["test"]
    print(f"  (test, for the record: availability {100 * t_b['mean_class_availability']:.1f}% -> "
          f"{100 * t_c['mean_class_availability']:.1f}%, natural HMI {t_b['natural_hmi']} -> {t_c['natural_hmi']}, "
          f"injected stuck HMI {t_b['injected_hmi']['stuck_10s']} -> {t_c['injected_hmi']['stuck_10s']})")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
