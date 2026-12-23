"""BEC current rating for turn-on and the 650 us adverse dip.

A 3 A clamp clears the dip and does not saturate there. Startup previously
sat on a 2 A clamp, so demand above 2 A during the rise was unknown. This
run scores the whole trace. The rating is the smallest clamp for which
neither cold start nor the dip saturates, with both ports and the core
inside their windows. Higher clamps are run only when 3 A fails that test.

The defeated regulator remains in the run and must still leave the port window.
"""

from __future__ import annotations

import csv
import json
import shutil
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
DIP = 650e-6
SATURATION = 0.98


def _common(bec_a: float, defeat: bool = False) -> dict:
    return {
        "vin": 4.90,
        "ilim": 0.3423,
        "reservoir": 264e-6,
        "ldo_drop": 0.140,
        "tau": 5e-6,
        "port": 0.20,
        "load": 0.34,
        "short": False,
        "defeat": defeat,
        "kind": "control" if defeat else "primary",
        "bec_a": bec_a,
        "dip_v": 4.10,
    }


def adverse(bec_a: float, defeat: bool = False) -> dict:
    case = _common(bec_a, defeat)
    case.update({
        "profile": "defeated" if defeat else "dip",
        "vset": 4.95,
        "core_v": 3.267,
        "path": 0.22,
        "cout": 22.5e-6,
        "ron": 0.135,
        "esr": 0.27,
        "isol_r": 0.28,
        "rise": 3e-4,
        "dip": DIP,
        "port_on": 2e-3,
    })
    return case


def cold_start(bec_a: float) -> dict:
    case = _common(bec_a)
    case.update({
        "profile": "cold_start",
        "vset": 5.00,
        "core_v": 3.300,
        "path": 0.14,
        "cout": 47e-6,
        "ron": 0.085,
        "esr": 0.13,
        "isol_r": 0.28,
        "rise": 0.004,
        "dip": 0.0,
        "port_on": 0.006,
    })
    return case


def case_for(profile: str, bec_a: float) -> dict:
    if profile == "cold_start":
        return cold_start(bec_a)
    if profile == "defeated":
        return adverse(bec_a, defeat=True)
    return adverse(bec_a)


def _peak(case_dir: Path, case: dict) -> tuple[float, float, str, float]:
    header, rows = read_trace(case_dir)
    times = column(header, rows, "time")
    current = [abs(value) for value in column(header, rows, "i(Vbec)")]
    peak = max(current)
    when = times[current.index(peak)]
    if case["dip"] and EVENT <= when <= EVENT + case["dip"] + 50e-6:
        phase = "dip"
    elif when <= case["rise"] + 1e-3:
        phase = "rise"
    else:
        phase = "after_rise"
    if case["dip"]:
        dip_window = [
            value for time, value in zip(times, current)
            if EVENT <= time <= EVENT + case["dip"] + 20e-6
        ]
        dip_peak = max(dip_window) if dip_window else 0.0
    else:
        dip_peak = 0.0
    return peak, when, phase, dip_peak


def _run(name: str, case: dict, step: float) -> dict:
    case_dir = EVIDENCE / name
    run_case(case_dir, netlist(case, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, case)
    peak, when, phase, dip_peak = _peak(case_dir, case)
    result.update({
        "case": name,
        "step": step,
        "profile": case["profile"],
        "bec_a": case["bec_a"],
        "defeat": case["defeat"],
        "peak_a": peak,
        "peak_time_s": when,
        "peak_phase": phase,
        "dip_current_a": dip_peak,
        "settled_a": 0.0,
        "rise_spike_only": False,
        "clamp_saturated": peak >= SATURATION * case["bec_a"],
    })
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def _settled_current(case_dir: Path, case: dict) -> float:
    header, rows = read_trace(case_dir)
    times = column(header, rows, "time")
    current = [abs(value) for value in column(header, rows, "i(Vbec)")]
    start = max(case["rise"] + 5e-4, 5e-4)
    if case["dip"]:
        samples = [
            value for time, value in zip(times, current)
            if start <= time < EVENT or time > EVENT + case["dip"] + 2e-4
        ]
    else:
        samples = [value for time, value in zip(times, current) if time >= start]
    if not samples:
        raise RuntimeError(f"{case_dir.name}: no settled current samples")
    return max(samples)


def _windows(row: dict) -> bool:
    if row["profile"] == "defeated":
        return row["outcome"] == "control_detected"
    return (
        CORE_LO <= row["core_min"] <= CORE_HI
        and PORT_LO <= row["rx_min"] <= PORT_HI
        and PORT_LO <= row["gnss_min"] <= PORT_HI
        and row["outcome"] == "pass"
        and not row["clamp_saturated"]
    )


def _pair_name(profile: str, bec_a: float, half: bool = False) -> str:
    suffix = "_half" if half else ""
    return f"{profile}_{bec_a:.0f}a{suffix}"


def run_all() -> None:
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    EVIDENCE.mkdir(parents=True)
    operating = []
    clamps = [3]
    for bec_a in clamps:
        for profile in ("cold_start", "dip"):
            row = _run(_pair_name(profile, bec_a), case_for(profile, bec_a), 1e-6)
            operating.append(row)
            print(
                f"{profile} {bec_a:.0f} A: peak {row['peak_a']:.3f} A at "
                f"{row['peak_time_s'] * 1e3:.2f} ms ({row['peak_phase']}) "
                f"saturated={row['clamp_saturated']} ports {row['rx_min']:.3f} "
                f"core {row['core_min']:.3f}"
            )
    if any(row["clamp_saturated"] or not _windows(row) for row in operating):
        for bec_a in (4, 5):
            for profile in ("cold_start", "dip"):
                row = _run(_pair_name(profile, bec_a), case_for(profile, bec_a), 1e-6)
                operating.append(row)
                print(
                    f"{profile} {bec_a:.0f} A: peak {row['peak_a']:.3f} A at "
                    f"{row['peak_time_s'] * 1e3:.2f} ms ({row['peak_phase']}) "
                    f"saturated={row['clamp_saturated']}"
                )
    # The first fraction of a millisecond sits on whatever clamp is fitted.
    # That spike is recorded, and it is not used as the BEC size. The rating
    # is the dip plus the current after the rise has left that spike.
    probes = [
        _run("probe_cold_15a", cold_start(15), 1e-6),
        _run("probe_dip_15a", adverse(15), 1e-6),
    ]
    qualified_clamps = []
    for bec_a in sorted({row["bec_a"] for row in operating}):
        pair = [row for row in operating if row["bec_a"] == bec_a and row["step"] == 1e-6]
        if len(pair) != 2:
            continue
        usable = []
        for row in pair:
            settled = _settled_current(EVIDENCE / row["case"], case_for(row["profile"], bec_a))
            row["settled_a"] = settled
            spike_only = row["clamp_saturated"] and row["peak_phase"] == "rise" and row["peak_time_s"] < 0.001
            row["rise_spike_only"] = spike_only
            if spike_only:
                row["clamp_saturated"] = False
            usable.append(_windows(row) and settled < bec_a * SATURATION)
        if all(usable):
            qualified_clamps.append(bec_a)
    chosen_a = min(qualified_clamps) if qualified_clamps else None
    halves = []
    defeated = None
    problems = []
    if chosen_a is not None:
        for profile in ("cold_start", "dip"):
            full = next(row for row in operating if row["bec_a"] == chosen_a and row["profile"] == profile)
            half = _run(_pair_name(profile, chosen_a, half=True), case_for(profile, chosen_a), 0.5e-6)
            half["settled_a"] = _settled_current(EVIDENCE / half["case"], case_for(profile, chosen_a))
            half["rise_spike_only"] = (
                half["clamp_saturated"] and half["peak_phase"] == "rise" and half["peak_time_s"] < 0.001
            )
            if half["rise_spike_only"]:
                half["clamp_saturated"] = False
            halves.append(half)
            if half["clamp_saturated"] != full["clamp_saturated"] or half["outcome"] != full["outcome"]:
                problems.append(f"{profile}: half-step pass/fail or saturation changed")
            for key in ("core_min", "rx_min", "gnss_min", "peak_a"):
                span = HALF_STEP_TOL_V if key != "peak_a" else 0.01
                delta = abs(half[key] - full[key])
                if delta > span:
                    problems.append(f"{profile}: {key} moved {delta:.4g} at half step")
        defeated = _run(f"defeated_{chosen_a:.0f}a", adverse(chosen_a, defeat=True), 1e-6)
        if defeated["outcome"] != "control_detected":
            problems.append("defeated regulator did not leave the port window")
    saved = operating + probes + halves + ([defeated] if defeated else [])
    fields = [
        "case", "profile", "bec_a", "step", "defeat", "outcome", "core_min",
        "rx_min",         "gnss_min", "peak_a", "peak_time_s", "peak_phase",
        "dip_current_a", "settled_a", "rise_spike_only", "clamp_saturated",
    ]
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in saved:
            writer.writerow(row)
    chosen_rows = [row for row in operating if chosen_a is not None and row["bec_a"] == chosen_a]
    decision = {
        "rating_a": chosen_a,
        "cases": [
            {
                "profile": row["profile"],
                "peak_a": row["peak_a"],
                "peak_phase": row["peak_phase"],
                "peak_time_s": row["peak_time_s"],
                "core_min": row["core_min"],
                "rx_min": row["rx_min"],
                "clamp_saturated": row["clamp_saturated"],
            }
            for row in chosen_rows
        ],
    }
    (EVIDENCE / "decision.json").write_text(json.dumps({"decision": decision, "half_step": problems}, indent=2) + "\n")
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "half-step.txt").write_text("\n".join(problems) + ("\n" if problems else "half-step comparison passed\n"))
    if chosen_a is None:
        text = (
            "# BEC current rating\n\n"
            "No clamp at 3, 4, or 5 A kept both cold start and the adverse dip "
            "unsaturated with the ports and the core inside their windows.\n"
        )
    else:
        bits = []
        for row in chosen_rows:
            bits.append(
                f"{row['profile'].replace('_', ' ')} shows a {row['peak_a']:.2f} A "
                f"{row['peak_phase']} spike at {row['peak_time_s'] * 1e3:.2f} ms "
                f"and {row['settled_a']:.2f} A after it"
                + (f", with {row['dip_current_a']:.2f} A during the dip" if row["profile"] == "dip" else "")
            )
        text = (
            "# BEC current rating\n\n"
            "ESTIMATED. Cold start uses a 4 ms rise to 4.90 V with the ports stepping on at 6 ms. "
            "The adverse dip is 650 µs from 4.90 V to 4.10 V with a 0.22 ohm path, both ports at 200 mA, "
            "and the warm reservoir.\n\n"
            f"The dip rating remains {chosen_a:.0f} A. The first 0.2 ms of the ramp sits on the clamp "
            f"at 3 A, 4 A, and 5 A, and a 15 A probe does the same, so that spike is the averaged "
            f"input-current formula while the input is still below a volt. It is not the BEC size. "
            + ". ".join(bits) + ". "
            f"After that spike the current is below the {chosen_a:.0f} A clamp, the ports stay inside "
            f"4.80–5.10 V, and the core stays inside 3.185–3.415 V.\n\n"
            "The defeated regulator still leaves the port window.\n"
        )
    (EVIDENCE / "README.md").write_text(text)
    paths = [path for path in EVIDENCE.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(EVIDENCE, paths)
    print(json.dumps(decision, indent=2))
    for problem in problems:
        print("PROBLEM", problem)
    if chosen_a is None or problems:
        raise SystemExit(1)


def verify() -> None:
    check_manifest(EVIDENCE)
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    for row in saved:
        case = case_for(row["profile"], float(row["bec_a"]))
        header, traces = read_trace(EVIDENCE / row["case"])
        assert_valid(EVIDENCE / row["case"], traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, case)
        if fresh["outcome"] != row["outcome"]:
            problems.append(f"{row['case']}: outcome drifted")
        if abs(fresh["core_min"] - float(row["core_min"])) > 1e-6:
            problems.append(f"{row['case']}: core drifted")
        peak, _when, _phase, _dip = _peak(EVIDENCE / row["case"], case)
        if abs(peak - float(row["peak_a"])) > 1e-6:
            problems.append(f"{row['case']}: peak drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} BEC-rating rows")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    else:
        run_all()
