"""LOCKED promotion rule: does a candidate beat the baseline on the gauntlet's DEV split?

A candidate is better only if ALL hold on dev:
  1. natural HMI == 0                                (never confidently wrong on real terrain)
  2. injected HMI (single and stuck 10 s) <= baseline (no worse under attack)
  3. mean per-class availability > baseline + 0.5 points (a real gain, not noise)
Test-split numbers are printed for the record and play no part in the decision.
Both score files must come from the same locked scorer.

Usage: python compare_gauntlet.py BASELINE.json CANDIDATE.json   (exit 0 = promote, 1 = reject)
"""

import json
import sys

MIN_GAIN = 0.005


def decide(base, cand):
    if base["scorer_sha256"] != cand["scorer_sha256"]:
        return False, ["scored by different scorers"]
    b, c = base["summary"]["dev"], cand["summary"]["dev"]
    why = []
    if c["natural_hmi"] != 0:
        why.append(f"dev natural HMI {c['natural_hmi']} (must be 0)")
    for k, v in c["injected_hmi"].items():
        if v > b["injected_hmi"][k]:
            why.append(f"dev injected HMI {k}: {v} > baseline {b['injected_hmi'][k]}")
    gain = c["mean_class_availability"] - b["mean_class_availability"]
    if gain <= MIN_GAIN:
        why.append(f"dev availability gain {100 * gain:+.2f} points (needs > {100 * MIN_GAIN:.1f})")
    return not why, why or [f"dev availability {100 * gain:+.2f} points, integrity held"]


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
