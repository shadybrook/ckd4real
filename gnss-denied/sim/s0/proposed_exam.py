"""PROPOSED correction to the exam (not the locked exam; adopting it is the owner's decision).

Runs the locked scorer's own code, unchanged, with two declared differences:
  1. flights whose attitude error persists as a real one does (rederive_flights.py), same size as before;
  2. systems may also read the onboard sensitivity fields (attitude.FIELDS: how far a tilt or height error
     would move this fix), which contain no truth.
Usage: python proposed_exam.py --flights DIR --system MODULE --out FILE.json
"""
import argparse
import sys
from pathlib import Path

import evaluate_gauntlet as eg
from estimator import FIX_FIELDS


def main():
    ap = argparse.ArgumentParser()
    for k in ("flights", "system", "out"):
        ap.add_argument(f"--{k}", required=True)
    a = ap.parse_args()
    eg.GAUNTLET, eg.VISIBLE = Path(a.flights), eg.VISIBLE | set(FIX_FIELDS)
    sys.argv = ["evaluate_gauntlet.py", "--system", a.system, "--out", a.out]
    eg.main()


if __name__ == "__main__":
    main()
