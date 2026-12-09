"""Find the smallest BEC current clamp that clears the 650 us adverse dip.

The accessory envelope already holds the voltage windows at a 2 A clamp, and
that clamp conducts during the dip. This sweep raises the clamp through
2, 3, 4, and 5 A. The rating is the smallest value that does not saturate
during the dip while both ports and the core stay inside their windows.

The defeated regulator remains in the run and must still leave the port window.
"""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

from accessory_power import (
    CORE_HI,
    CORE_LO,
    EVENT,
    HALF_STEP_TOL_V,
    PORT_HI,
    PORT_LO,
    STOP,
    metrics_for,
    netlist,
)
from simharness import (
    assert_valid,
    check_manifest,
    column,
    engine_version,
    read_trace,
    run_case,
    write_manifest,
)

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE = ROOT / "evidence" / "phase2" / "sim-review" / "bec-rating"
CLAMPS = (2, 3, 4, 5)
DIP = 650e-6
SATURATION = 0.98


def adverse(bec_a: float, defeat: bool = False) -> dict:
    case = {
        "vin": 4.90,
        "vset": 4.95,
        "core_v": 3.267,
        "path": 0.22,
        "cout": 22.5e-6,
        "tau": 5e-6,
        "ron": 0.135,
        "ilim": 0.3423,
        "reservoir": 264e-6,
        "esr": 0.27,
        "isol_r": 0.28,
        "ldo_drop": 0.140,
        "rise": 3e-4,
        "dip": DIP,
        "dip_v": 4.10,
        "port": 0.20,
        "port_on": 2e-3,
        "short": False,
        "defeat": defeat,
        "load": 0.34,
        "kind": "control" if defeat else "primary",
        "bec_a": bec_a,
    }
    return case


def dip_current(case_dir: Path) -> float:
    header, rows = read_trace(case_dir)
    times = column(header, rows, "time")
    current = column(header, rows, "i(Vbec)")
    window = [
        abs(value)
        for time, value in zip(times, current)
        if EVENT <= time <= EVENT + DIP + 20e-6
    ]
    if not window:
        raise RuntimeError(f"{case_dir.name}: dip window is empty")
    return max(window)


def _run(name: str, case: dict, step: float) -> dict:
    case_dir = EVIDENCE / name
    run_case(case_dir, netlist(case, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, case)
    peak = dip_current(case_dir)
    result.update({
        "case": name,
        "step": step,
        "bec_a": case["bec_a"],
        "defeat": case["defeat"],
        "dip_current_a": peak,
        "clamp_saturated": peak >= SATURATION * case["bec_a"],
    })
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def _windows(row: dict) -> bool:
    return (
        CORE_LO <= row["core_min"] <= CORE_HI
        and PORT_LO <= row["rx_min"] <= PORT_HI
        and PORT_LO <= row["gnss_min"] <= PORT_HI
        and row["outcome"] == "pass"
    )


def run_all() -> None:
    rows = []
    for bec_a in CLAMPS:
        row = _run(f"dip650_{bec_a:.0f}a", adverse(bec_a), 1e-6)
        rows.append(row)
        print(
            f"{bec_a:.0f} A: ports {row['rx_min']:.3f}/{row['gnss_min']:.3f} "
            f"core {row['core_min']:.3f} dip {row['dip_current_a']:.3f} A "
            f"saturated={row['clamp_saturated']}"
        )
    qualified = [
        row for row in rows
        if not row["clamp_saturated"] and _windows(row)
    ]
    chosen = min(qualified, key=lambda row: row["bec_a"]) if qualified else None
    half = None
    defeated = []
    defeated.append(_run("defeated_2a", adverse(2, defeat=True), 1e-6))
    if chosen:
        half = _run(f"dip650_{chosen['bec_a']:.0f}a_half", adverse(chosen["bec_a"]), 0.5e-6)
        if chosen["bec_a"] != 2:
            defeated.append(_run(f"defeated_{chosen['bec_a']:.0f}a", adverse(chosen["bec_a"], defeat=True), 1e-6))
    problems = []
    if half and chosen:
        if half["outcome"] != chosen["outcome"] or half["clamp_saturated"] != chosen["clamp_saturated"]:
            problems.append("half-step pass/fail or saturation changed")
        for key in ("core_min", "rx_min", "gnss_min"):
            delta = abs(half[key] - chosen[key])
            if delta > HALF_STEP_TOL_V:
                problems.append(f"{key} moved {delta * 1e3:.2f} mV at half step")
    for row in defeated:
        if row["outcome"] != "control_detected":
            problems.append(f"{row['case']} did not fail the port window")
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "bec_a", "step", "defeat", "outcome", "core_min", "rx_min",
        "gnss_min", "dip_current_a", "clamp_saturated",
    ]
    saved = rows + ([half] if half else []) + defeated
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in saved:
            writer.writerow(row)
    decision = {
        "rating_a": None if chosen is None else chosen["bec_a"],
        "dip_current_a": None if chosen is None else chosen["dip_current_a"],
        "core_min": None if chosen is None else chosen["core_min"],
        "rx_min": None if chosen is None else chosen["rx_min"],
        "gnss_min": None if chosen is None else chosen["gnss_min"],
    }
    (EVIDENCE / "decision.json").write_text(json.dumps({"decision": decision, "half_step": problems}, indent=2) + "\n")
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "half-step.txt").write_text("\n".join(problems) + ("\n" if problems else "half-step comparison passed\n"))
    if chosen:
        text = (
            "# BEC current rating\n\n"
            "ESTIMATED. Adverse 650 µs dip, 4.90 V pre-dip, 0.22 ohm source path, "
            "both ports at 200 mA, warm reservoir ESR.\n\n"
            f"The smallest clamp that does not saturate during the dip, with both ports "
            f"inside 4.80–5.10 V and the core inside 3.185–3.415 V, is {chosen['bec_a']:.0f} A. "
            f"The dip draws {chosen['dip_current_a']:.2f} A. "
            f"Port minimum {chosen['rx_min']:.3f} V. Core minimum {chosen['core_min']:.3f} V.\n\n"
            "The defeated regulator still leaves the port window.\n"
        )
    else:
        text = (
            "# BEC current rating\n\n"
            "No clamp from 2 A to 5 A stayed unsaturated while the ports and the core held their windows.\n"
        )
    (EVIDENCE / "README.md").write_text(text)
    paths = [path for path in EVIDENCE.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(EVIDENCE, paths)
    print(json.dumps(decision, indent=2))
    for problem in problems:
        print("PROBLEM", problem)
    if chosen is None or problems:
        raise SystemExit(1)


def verify() -> None:
    check_manifest(EVIDENCE)
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    for row in saved:
        case = adverse(float(row["bec_a"]), defeat=row["defeat"] == "True")
        header, traces = read_trace(EVIDENCE / row["case"])
        assert_valid(EVIDENCE / row["case"], traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, case)
        if fresh["outcome"] != row["outcome"]:
            problems.append(f"{row['case']}: outcome drifted")
        if abs(fresh["core_min"] - float(row["core_min"])) > 1e-6:
            problems.append(f"{row['case']}: core drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} BEC-rating rows")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    else:
        run_all()
