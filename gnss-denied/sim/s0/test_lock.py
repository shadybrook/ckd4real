"""Tripwire: the gauntlet scorer, promotion rule and site data must match their recorded lock.

A change here is not a bug to fix by re-locking: re-locking is a human decision, recorded in the
README with the reason. Run: python test_lock.py
"""

import hashlib
import json
from pathlib import Path

import evaluate_gauntlet as eg

HERE = Path(__file__).resolve().parent


def main():
    locked = json.loads(eg.LOCK.read_text())
    now = eg.lock_state()
    assert locked == now, "scorer or site data changed since lock"
    print("  ok: scorer", now["scorer_sha256"][:12], "and", len(now["sites"]), "sites match the lock")
    print("  ok: promotion rule", now["promotion_rule_sha256"][:12], "matches the lock")
    for site, m in now["sites"].items():
        man = json.loads((eg.SITES / site / "manifest.json").read_text())
        for role in ("world", "map", "dem"):
            f = eg.SITES / site / man["files"][role]["file"]
            assert hashlib.sha256(f.read_bytes()).hexdigest() == m[role], f"{site} {role} file differs from manifest"
    print("  ok: every site file matches its manifest checksum")
    print("LOCK CHECKS PASSED")


if __name__ == "__main__":
    main()
