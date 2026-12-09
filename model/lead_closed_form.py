"""Closed-form cross-check of the ESC lead sweep, with no simulator.

The motor line is a first-order RC: the driver bound, the series resistor,
and the 4.5 ohm switch charge the lead capacitance, with the 100 kOhm
pulldown in parallel. The 1.25 us pulse width is measured at the 2.0 V and
0.8 V thresholds, exactly as motor_series.py scores the ngspice trace. The
5 ns source edges are treated as steps, which is the only approximation.

--verify recomputes every saved ngspice pulse case in motor-lead and
motor-series and requires the same pass/fail. The continuous table then
gives the largest lead each resistor holds, so a measured ESC input
capacitance maps straight to a resistor without another sweep.

ESTIMATED. This is a second method on the same envelope, not a new limit.
"""

from __future__ import annotations

import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SWEEPS = (
    ROOT / "evidence" / "phase2" / "sim-review" / "motor-lead" / "results.csv",
    ROOT / "evidence" / "phase2" / "sim-review" / "motor-series" / "results.csv",
)
OUT = ROOT / "evidence" / "phase2" / "alternatives" / "lead-closed-form.csv"

VDD = 3.3
PULSE = 1.25e-6
VIH = 2.0
VIL = 0.8
WIDTH_MIN = PULSE * 0.90
WIDTH_MAX = PULSE * 1.10
PULLDOWN = 100e3
SWITCH_R = 4.5
SHORT_R = 0.05
PIN_ABSOLUTE = 0.020
PIN_ORDINARY = 0.008
WEAK_DRIVER = 65.0
# Largest width error against ngspice that still counts as agreement.
WIDTH_TOL_S = 10e-9

TABLE_RESISTORS = (162, 180, 200, 220, 240, 270, 300, 330, 360, 390, 412, 430, 470, 510)


def _loop_r(rseries: float, rdrv: float) -> float:
    return rseries + rdrv + SWITCH_R + (1e-3 if rdrv == 0 else 0.0)


def widths(rseries: float, rdrv: float, cap: float) -> tuple[float, float]:
    r = _loop_r(rseries, rdrv)
    v_final = VDD * PULLDOWN / (PULLDOWN + r)
    tau = cap * r * PULLDOWN / (r + PULLDOWN)
    v_peak = v_final * (1 - math.exp(-PULSE / tau))

    def width(level: float) -> float:
        if v_peak <= level or v_final <= level:
            return float("nan")
        rise = -tau * math.log(1 - level / v_final)
        fall = tau * math.log(v_peak / level)
        return PULSE - rise + fall

    return width(VIH), width(VIL)


def pulse_ok(rseries: float, rdrv: float, cap: float) -> bool:
    high, low = widths(rseries, rdrv, cap)
    return (
        not math.isnan(high)
        and not math.isnan(low)
        and high >= WIDTH_MIN
        and low <= WIDTH_MAX
    )


def short_current(rseries: float, rdrv: float) -> float:
    return VDD / (rseries + rdrv + SWITCH_R + SHORT_R + (1e-3 if rdrv == 0 else 0.0))


def largest_lead(rseries: float, rdrv: float) -> float:
    low, high = 1e-12, 10e-9
    for _ in range(80):
        middle = (low + high) / 2
        if pulse_ok(rseries, rdrv, middle):
            low = middle
        else:
            high = middle
    return low


def compare() -> tuple[int, float, list[str]]:
    checked = 0
    worst = 0.0
    problems = []
    for path in SWEEPS:
        with path.open() as handle:
            for row in csv.DictReader(handle):
                if row["kind"] != "pulse":
                    continue
                rseries = float(row["rseries"])
                rdrv = float(row["rdrv"])
                cap = float(row["cap_f"])
                high, low = widths(rseries, rdrv, cap)
                saved_ok = row["pulse_ok"] == "True"
                if pulse_ok(rseries, rdrv, cap) != saved_ok:
                    problems.append(f"{path.parent.name}/{row['case']}: pass/fail differs")
                for mine, theirs in ((high, row["width_2v0"]), (low, row["width_0v8"])):
                    if theirs and not math.isnan(mine):
                        worst = max(worst, abs(mine - float(theirs)))
                checked += 1
    if worst > WIDTH_TOL_S:
        problems.append(f"width error {worst * 1e9:.2f} ns exceeds {WIDTH_TOL_S * 1e9:.0f} ns")
    return checked, worst, problems


def control() -> list[str]:
    """The fitted 33 ohm part must still be reported above 20 mA."""
    current = short_current(33, 0.0)
    if current <= PIN_ABSOLUTE:
        return [f"33 ohm control passed at {current * 1e3:.2f} mA"]
    return []


def table() -> list[dict]:
    rows = []
    for rseries in TABLE_RESISTORS:
        stiff = short_current(rseries, 0.0)
        weak = short_current(rseries, WEAK_DRIVER)
        rows.append({
            "rseries_ohm": rseries,
            "stiff_short_ma": round(stiff * 1e3, 2),
            "weak_short_ma": round(weak * 1e3, 2),
            "within_8ma": stiff <= PIN_ORDINARY,
            "within_20ma": stiff <= PIN_ABSOLUTE,
            "largest_lead_weak_pf": round(largest_lead(rseries, WEAK_DRIVER) * 1e12),
            "largest_lead_stiff_pf": round(largest_lead(rseries, 0.0) * 1e12),
        })
    return rows


def main(verify_only: bool) -> None:
    checked, worst, problems = compare()
    problems += control()
    print(f"compared {checked} ngspice pulse cases, largest width error {worst * 1e9:.2f} ns")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    rows = table()
    if verify_only:
        with OUT.open() as handle:
            saved = list(csv.DictReader(handle))
        fresh = [{key: str(value) for key, value in row.items()} for row in rows]
        if saved != fresh:
            print("lead-closed-form.csv drifted")
            raise SystemExit(1)
        print(f"verified {len(saved)} closed-form rows")
        return
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    for row in rows:
        print(
            f"{row['rseries_ohm']:>4} ohm  stiff short {row['stiff_short_ma']:6.2f} mA  "
            f"largest lead {row['largest_lead_weak_pf']:>4} pF weak, "
            f"{row['largest_lead_stiff_pf']:>4} pF stiff"
        )


if __name__ == "__main__":
    main("--verify" in sys.argv)
