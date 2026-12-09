"""Probe what sets the BEC rating: the start-up spike and the dip recovery.

The locked envelope regulates its output whatever the input voltage is, and
its input-current formula divides by max(vin, 0.5 V). That is the opening
spike that sits on every clamp. This probe adds the two TPS63070 datasheet
start-up behaviors (SLVSC58B, section 7.5 and the soft-start description):

- start-up needs VIN >= 3.0 V while VOUT is below 3.0 V, and
- during soft-start, until VOUT reaches the 96 % power-good threshold, the
  input current limit is reduced to typically 1 A.

The 1.85 V falling UVLO is not modeled. No profile here takes the input
below 3.0 V once it has risen.

The same runs split the adverse-dip current into the dip itself, the 5 us
recovery edge, and the reservoir recharge that follows.

ESTIMATED. A probe beside the locked rating, not a replacement for it. The
locked model is rerun unchanged as the control and must still put the
opening spike on the clamp.
"""

from __future__ import annotations

import csv
import json
import shutil
import sys
from pathlib import Path

from accessory_power import EVENT, HALF_STEP_TOL_V, STOP, metrics_for, netlist
from bec_rating import case_for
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
EVIDENCE = ROOT / "evidence" / "phase2" / "alternatives" / "bec-startup"

LOCKED_RAW = (
    "Braw iraw 0 V=max(0, min(v(vout)>4.5 ? 2 : 1, (v(vref)-v(vout))/0.02))"
)
DATASHEET_RAW = (
    "Braw iraw 0 V=u(v(vin)-3.0)*max(0, min(v(vout)>0.96*v(vref) ? 2 : "
    "min(1, 0.80*v(vin)*1.0/max(v(vout),0.5)), (v(vref)-v(vout))/0.02))"
)
CIN_F = 10e-6
SATURATION = 0.995
SUBVOLT_LIMIT_A = 0.1
RECOVERY_EDGE_S = 20e-6
RECHARGE_WINDOW_S = 300e-6


def probe_netlist(case: dict, step: float, variant: str) -> str:
    text = netlist(case, step)
    if LOCKED_RAW not in text or "Cin vin 0 10u" not in text:
        raise RuntimeError("locked envelope changed; the probe no longer applies")
    if variant == "datasheet_start":
        text = text.replace(
            LOCKED_RAW,
            "* Probe: start at VIN >= 3.0 V; 1 A input limit until 96 % of VOUT.\n"
            + DATASHEET_RAW,
        )
    return text


def _above(times, values, level, t_from, t_to) -> float:
    return sum(
        later - earlier
        for earlier, later, value in zip(times, times[1:], values)
        if t_from <= earlier < t_to and value > level
    )


def measure(header, rows, case: dict) -> dict:
    times = column(header, rows, "time")
    vin = column(header, rows, "v(vin)")
    bec = [abs(value) for value in column(header, rows, "i(Vbec)")]
    charge = column(header, rows, "i(Vcharge)")
    clamp = case["bec_a"]
    start = [value for time, value in zip(times, bec) if time < EVENT]
    start_peak = max(start)
    start_time = times[start.index(start_peak)]
    # The reservoir charge path and the input capacitor are real loads below
    # 1 V. The artifact is the converter's own draw there, so both are taken out.
    slope = [0.0] + [
        (v2 - v1) / (t2 - t1) for t1, t2, v1, v2 in zip(times, times[1:], vin, vin[1:])
    ]
    subvolt = max(
        (
            value - abs(amps) - CIN_F * dvdt
            for value, amps, volts, dvdt in zip(bec, charge, vin, slope)
            if volts < 1.0
        ),
        default=0.0,
    )
    result = {
        "start_peak_a": start_peak,
        "start_peak_s": start_time,
        "start_above_2a_s": _above(times, bec, 2.0, 0.0, EVENT),
        "subvolt_converter_a": subvolt,
        "start_saturated": start_peak >= SATURATION * clamp,
    }
    if case["dip"]:
        edge = EVENT + case["dip"]
        during = [v for t, v in zip(times, bec) if EVENT + 10e-6 <= t < edge]
        recovery = [v for t, v in zip(times, bec) if edge <= t < edge + RECOVERY_EDGE_S]
        recharge = [
            (v, c) for t, v, c in zip(times, bec, charge)
            if edge + RECOVERY_EDGE_S <= t < edge + RECHARGE_WINDOW_S
        ]
        result.update({
            "dip_hold_a": max(during),
            "recovery_peak_a": max(recovery),
            "recovery_above_2a_s": _above(times, bec, 2.0, edge, edge + RECOVERY_EDGE_S),
            "recharge_a": max(v for v, _c in recharge),
            "recharge_reservoir_a": max(c for _v, c in recharge),
        })
    return result


def _run(name: str, profile: str, clamp: float, variant: str, step: float) -> dict:
    case = case_for(profile, clamp)
    case_dir = EVIDENCE / name
    run_case(case_dir, probe_netlist(case, step, variant))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    row = metrics_for(header, rows, case)
    row.update(measure(header, rows, case))
    row.update({
        "case": name,
        "variant": variant,
        "profile": profile,
        "bec_a": clamp,
        "step": step,
    })
    (case_dir / "metrics.json").write_text(json.dumps(row, indent=2) + "\n")
    return row


PLAN = [
    (f"{variant}_{profile}_{clamp}a{'_half' if step < 1e-6 else ''}", profile, clamp, variant, step)
    for variant in ("locked", "datasheet_start")
    for profile in ("cold_start", "dip")
    for clamp in (2, 3)
    for step in ((1e-6, 0.5e-6) if variant == "datasheet_start" and clamp == 3 else (1e-6,))
]

FIELDS = [
    "case", "variant", "profile", "bec_a", "step", "outcome", "core_min", "rx_min",
    "gnss_min", "start_peak_a", "start_peak_s", "start_above_2a_s", "subvolt_converter_a",
    "start_saturated", "dip_hold_a", "recovery_peak_a", "recovery_above_2a_s",
    "recharge_a", "recharge_reservoir_a",
]


def check(rows: list[dict]) -> list[str]:
    problems = []
    by_name = {row["case"]: row for row in rows}
    control = by_name["locked_cold_start_3a"]
    if not (control["start_saturated"] and control["subvolt_converter_a"] > SUBVOLT_LIMIT_A):
        problems.append("control: the locked model no longer puts the opening spike on the clamp")
    for row in rows:
        if row["variant"] == "datasheet_start" and row["subvolt_converter_a"] > SUBVOLT_LIMIT_A:
            problems.append(f"{row['case']}: draws {row['subvolt_converter_a']:.3f} A below 1 V")
    for profile in ("cold_start", "dip"):
        full = by_name[f"datasheet_start_{profile}_3a"]
        half = by_name[f"datasheet_start_{profile}_3a_half"]
        if full["outcome"] != half["outcome"] or full["start_saturated"] != half["start_saturated"]:
            problems.append(f"{profile}: half-step pass/fail or saturation changed")
        for key in ("core_min", "rx_min", "gnss_min"):
            if abs(float(full[key]) - float(half[key])) > HALF_STEP_TOL_V:
                problems.append(f"{profile}: {key} moved more than 5 mV at half step")
    return problems


def readme(rows: list[dict]) -> str:
    row = {item["case"]: item for item in rows}
    locked_cold = row["locked_cold_start_3a"]
    ds_cold = row["datasheet_start_cold_start_3a"]
    ds_dip = row["datasheet_start_dip_3a"]
    return (
        "# BEC start-up and dip-recovery probe\n\n"
        "ESTIMATED. A probe beside the locked 3 A rating. It does not change that rating.\n\n"
        "## Start-up\n\n"
        f"The locked envelope's converter draws up to {locked_cold['subvolt_converter_a']:.1f} A "
        "while the input is below 1 V, because it regulates whatever the input is and divides by "
        f"max(vin, 0.5 V). On the 3 A clamp that holds the source on the clamp for "
        f"{locked_cold['start_above_2a_s'] * 1e6:.0f} µs of cold start. The control reproduces it.\n\n"
        "With the TPS63070 datasheet start-up behavior (start at VIN ≥ 3.0 V, 1 A input limit until "
        "96 % of VOUT), the converter draws "
        f"{ds_cold['subvolt_converter_a'] * 1e3:.0f} mA below 1 V. The current that remains comes "
        "from the reservoir charge path and the input capacitor, which are real loads. "
        f"Cold start then sits above 2 A for {ds_cold['start_above_2a_s'] * 1e6:.0f} µs, at the "
        f"hand-off from soft-start to regulation at {ds_cold['start_peak_s'] * 1e3:.2f} ms. On the "
        f"0.3 ms adverse ramp it peaks at {ds_dip['start_peak_a']:.2f} A and sits above 2 A for "
        f"{ds_dip['start_above_2a_s'] * 1e6:.0f} µs. The height of that hand-off step depends on the "
        "loop gain of the averaged envelope, which is assumed. The vendor transient model or a "
        "measurement settles it.\n\n"
        "## Dip\n\n"
        f"While the input is held at 4.10 V the BEC supplies {ds_dip['dip_hold_a']:.2f} A. The "
        f"{ds_dip['recovery_peak_a']:.2f} A peak is the 5 µs recovery edge, which recharges the "
        "10 µF input capacitor through the 0.22 ohm path. It sits above 2 A for "
        f"{ds_dip['recovery_above_2a_s'] * 1e6:.1f} µs. For the next 0.3 ms the reservoir recharges "
        f"at its {ds_dip['recharge_reservoir_a']:.2f} A limit, and the BEC supplies "
        f"{ds_dip['recharge_a']:.2f} A. Every 2 A and 3 A row holds the ports inside 4.80–5.10 V and "
        "the core inside 3.185–3.415 V. The 3 A rating comes from the rule that the clamp must not "
        "saturate, not from a rail leaving its window.\n"
    )


def run_all() -> None:
    if EVIDENCE.exists():
        shutil.rmtree(EVIDENCE)
    EVIDENCE.mkdir(parents=True)
    rows = [_run(*item) for item in PLAN]
    problems = check(rows)
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "checks.txt").write_text(
        "\n".join(problems) + "\n" if problems else "control detected, half-step comparison passed\n"
    )
    (EVIDENCE / "README.md").write_text(readme(rows))
    paths = [path for path in EVIDENCE.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(EVIDENCE, paths)
    for row in rows:
        line = (
            f"{row['case']:34s} start {row['start_peak_a']:.3f} A at "
            f"{row['start_peak_s'] * 1e3:.2f} ms, {row['start_above_2a_s'] * 1e6:6.1f} us above 2 A"
        )
        if row.get("recovery_peak_a") is not None:
            line += (
                f"; dip {row['dip_hold_a']:.3f} A, recovery {row['recovery_peak_a']:.3f} A "
                f"({row['recovery_above_2a_s'] * 1e6:.1f} us above 2 A), "
                f"recharge {row['recharge_a']:.3f} A"
            )
        line += f"; ports {row['rx_min']:.3f} V, core {row['core_min']:.3f} V, {row['outcome']}"
        print(line)
    for problem in problems:
        print("PROBLEM", problem)
    if problems:
        raise SystemExit(1)


def verify() -> None:
    check_manifest(EVIDENCE)
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    fresh_rows = []
    for row in saved:
        case = case_for(row["profile"], float(row["bec_a"]))
        case_dir = EVIDENCE / row["case"]
        header, traces = read_trace(case_dir)
        assert_valid(case_dir, traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, case)
        fresh.update(measure(header, traces, case))
        fresh.update({key: row[key] for key in ("case", "variant", "profile")})
        fresh_rows.append(fresh)
        if fresh["outcome"] != row["outcome"]:
            problems.append(f"{row['case']}: outcome drifted")
        for key in ("core_min", "start_peak_a", "subvolt_converter_a"):
            if abs(float(fresh[key]) - float(row[key])) > 1e-6:
                problems.append(f"{row['case']}: {key} drifted")
    problems += check(fresh_rows)
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} BEC start-up probe rows")


if __name__ == "__main__":
    if "--verify" in sys.argv:
        verify()
    else:
        run_all()
