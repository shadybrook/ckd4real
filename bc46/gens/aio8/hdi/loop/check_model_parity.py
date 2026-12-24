"""Gate: the board still matches what the stage 3 models assumed (gen/bc46.py MODEL_PARITY).

Netlist stage: every listed net carries at least the stated nominal capacitance (fitted parts only), and
every listed part (by MPN) sits on its net. PASS / FAIL, exit 1 on FAIL.
"""
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gen"))
import bc46  # noqa: E402


def cap_uF(value):
    m = re.match(r"([\d.]+)\s*(pF|nF|uF)", value)
    if not m:
        return None
    return float(m.group(1)) * {"pF": 1e-6, "nF": 1e-3, "uF": 1.0}[m.group(2)]


def main():
    spec = bc46.MODEL_PARITY
    on = {}
    for p in bc46.PARTS:
        for k, v in p["nets"].items():
            if k != "by_name" and v:
                on.setdefault(v, []).append(p)
    errors = []
    for net, (need, why) in spec["net_capacitance_min_uF"].items():
        caps = [p for p in on.get(net, []) if p["ref"].startswith("C") and p["bom"] and "GND" in p["nets"].values()]
        total = sum(cap_uF(p["value"]) or 0 for p in caps)
        print("  %-8s %7.2f uF nominal (need %g)" % (net, total, need))
        if total + 1e-9 < need:
            errors.append("%s has %.2f uF, model needs %g: %s" % (net, total, need, why))
    for mpn, net, why in spec["part_on_net"]:
        if not any(p["mpn"] == mpn for p in on.get(net, [])):
            errors.append("%s not on %s (%s)" % (mpn, net, why))
    print("check_model_parity:", "PASS" if not errors else "FAIL")
    for e in errors:
        print("  ", e)
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
