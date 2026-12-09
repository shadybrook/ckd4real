"""Choose the motor series resistor for a connector short and a DShot pulse.

The fitted 33 ohm part was simulated with the 65 ohm driver bound from the
STM32H743 VOH specification and sourced about 32 mA. A stiffer pin sources
more. This sweep treats a 0 ohm driver as the stiff bound and 65 ohm as the
weak bound that still meets VOH = VDD-1.3 V at 20 mA.

Two current ceilings are recorded. 20 mA is the per-pin absolute maximum.
8 mA is the datasheet's ordinary GPIO source current, before the relaxed
VOH at 20 mA. A sustained short is not an operating condition, so a resistor
that only reaches 20 mA still sits on the absolute maximum.

Harness capacitance is assumed. 100 pF is a short quad lead, 470 pF is a
longer lead, and 1 nF is an adverse bound. The switch adds its 4.5 ohm
maximum on resistance. This is not a DShot decoder and it is not a layout.
"""

from __future__ import annotations

import csv
import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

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
EVIDENCE = ROOT / "evidence" / "phase2" / "sim-review" / "motor-series"

STOP = 8e-6
STEP = 5e-9
PULSE_START = 1e-6
PULSE_WIDTH = 1.25e-6
VIH = 2.0
VIL = 0.8
WIDTH_MIN = 1.25e-6 * 0.90
WIDTH_MAX = 1.25e-6 * 1.10
PIN_ABSOLUTE = 0.020
PIN_ORDINARY = 0.008
SWITCH_R = 4.5

RESISTORS = (33, 68, 100, 150, 180, 220, 330, 470)
DRIVERS = (0.0, 65.0)
CAPS = (100e-12, 470e-12, 1e-9)


def _name(kind: str, rseries: float, rdrv: float, cap: float | None, step: float) -> str:
    drv = "stiff" if rdrv == 0 else "weak"
    cap_name = "short" if cap is None else f"c{int(cap * 1e12)}p"
    half = "_half" if step < STEP else ""
    return f"{kind}_r{int(rseries)}_{drv}_{cap_name}{half}"


def netlist(rseries: float, rdrv: float, cap: float | None, step: float) -> str:
    if cap is None:
        load = "Rshort esc 0 0.05\n"
        source = "Vdrv drv 0 PWL(0 0 0.2u 3.3 8u 3.3)\n"
    else:
        load = f"Charness esc 0 {cap:.8g}\nRpd esc 0 100k\n"
        source = (
            f"Vdrv drv 0 PULSE(0 3.3 {PULSE_START:.8g} 5n 5n {PULSE_WIDTH:.8g} 20u)\n"
        )
    return f"""* Motor series-resistor envelope. ESTIMATED.
* Rseries={rseries} ohm, Rdriver={rdrv} ohm, switch={SWITCH_R} ohm.
{source}
Rdrv drv pin {rdrv if rdrv else 1e-3}
Vsense pin series 0
Rseries series sw {rseries}
Rsw sw esc {SWITCH_R}
{load}
.control
set wr_vecnames
set wr_singlescale
set noaskquit
tran {step:.8g} {STOP:.8g} 0 {step:.8g}
wrdata trace.txt v(esc) i(Vsense)
quit
.endc
.end
"""


def _crossings(times, values, level: float) -> tuple[float | None, float | None]:
    rise = fall = None
    for earlier, later, left, right in zip(times, times[1:], values, values[1:]):
        if rise is None and left < level <= right:
            frac = (level - left) / (right - left)
            rise = earlier + frac * (later - earlier)
        elif rise is not None and fall is None and left >= level > right:
            frac = (left - level) / (left - right)
            fall = earlier + frac * (later - earlier)
            break
    return rise, fall


def metrics_for(header, rows, rseries: float, rdrv: float, cap: float | None) -> dict:
    times = column(header, rows, "time")
    esc = column(header, rows, "v(esc)")
    pin = [abs(value) for value in column(header, rows, "i(Vsense)")]
    if cap is None:
        tail = [value for time, value in zip(times, pin) if time >= STOP - 1e-6]
        current = sum(tail) / len(tail)
        return {
            "kind": "short",
            "rseries": rseries,
            "rdrv": rdrv,
            "cap_f": 0.0,
            "pin_a": current,
            "within_20ma": current <= PIN_ABSOLUTE,
            "within_8ma": current <= PIN_ORDINARY,
            "width_2v0": "",
            "width_0v8": "",
            "pulse_ok": "",
        }
    rise, fall = _crossings(times, esc, VIH)
    rise_l, fall_l = _crossings(times, esc, VIL)
    width_hi = (fall - rise) if rise is not None and fall is not None else float("nan")
    width_lo = (fall_l - rise_l) if rise_l is not None and fall_l is not None else float("nan")
    pulse_ok = (
        rise is not None
        and fall is not None
        and width_hi >= WIDTH_MIN
        and width_lo <= WIDTH_MAX
    )
    return {
        "kind": "pulse",
        "rseries": rseries,
        "rdrv": rdrv,
        "cap_f": cap,
        "pin_a": max(pin),
        "within_20ma": "",
        "within_8ma": "",
        "width_2v0": width_hi,
        "width_0v8": width_lo,
        "pulse_ok": pulse_ok,
    }


def jobs(step: float = STEP):
    work = []
    for rseries in RESISTORS:
        for rdrv in DRIVERS:
            work.append((rseries, rdrv, None, step))
            for cap in CAPS:
                work.append((rseries, rdrv, cap, step))
    return work


def _run_one(job):
    rseries, rdrv, cap, step = job
    name = _name("pulse" if cap else "short", rseries, rdrv, cap, step)
    case_dir = EVIDENCE / name
    run_case(case_dir, netlist(rseries, rdrv, cap, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, rseries, rdrv, cap)
    result["case"] = name
    result["step"] = step
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    return result


def _select(results: list[dict]) -> dict:
    shorts = [row for row in results if row["kind"] == "short" and row["step"] == STEP]
    pulses = [row for row in results if row["kind"] == "pulse" and row["step"] == STEP]
    chosen = None
    for rseries in RESISTORS:
        stiff = next(row for row in shorts if row["rseries"] == rseries and row["rdrv"] == 0)
        weak = next(row for row in shorts if row["rseries"] == rseries and row["rdrv"] == 65)
        if not (stiff["within_20ma"] and weak["within_20ma"]):
            continue
        # 100 pF is the working short-lead assumption. Longer leads are reported.
        related = [
            row for row in pulses
            if row["rseries"] == rseries and row["cap_f"] == 100e-12 and row["step"] == STEP
        ]
        if related and all(row["pulse_ok"] for row in related):
            ordinary = stiff["within_8ma"] and weak["within_8ma"]
            if chosen is None or (ordinary and not chosen["ordinary"]):
                chosen = {
                    "rseries": rseries,
                    "stiff_short_a": stiff["pin_a"],
                    "weak_short_a": weak["pin_a"],
                    "ordinary": ordinary,
                }
            if ordinary:
                break
    control = next(row for row in shorts if row["rseries"] == 33 and row["rdrv"] == 0)
    return {"choice": chosen, "control_short_a": control["pin_a"], "control_detected": control["pin_a"] > PIN_ABSOLUTE}


def _half_problems(results: list[dict], choice: dict | None) -> list[str]:
    if not choice:
        return ["no resistor passed, half-step not compared"]
    problems = []
    for rdrv, label in ((0.0, "stiff"), (65.0, "weak")):
        full = next(
            row for row in results
            if row["kind"] == "pulse" and row["rseries"] == choice["rseries"]
            and row["rdrv"] == rdrv and row["cap_f"] == 100e-12 and row["step"] == STEP
        )
        half = next(
            row for row in results
            if row["kind"] == "pulse" and row["rseries"] == choice["rseries"]
            and row["rdrv"] == rdrv and row["cap_f"] == 100e-12 and row["step"] == STEP / 2
        )
        if bool(full["pulse_ok"]) != bool(half["pulse_ok"]):
            problems.append(f"{label} pulse pass/fail changed at half step")
        delta = abs(float(full["width_2v0"]) - float(half["width_2v0"]))
        if delta > 5e-9:
            problems.append(f"{label} 2.0 V width moved {delta * 1e9:.1f} ns")
    return problems


def run_all() -> None:
    work = jobs(STEP)
    if True:
        # Half-step the pulse cases. The selected resistor is unknown until the
        # main grid finishes, so the 100 pF pulses are all repeated and the
        # comparison keeps only the chosen value.
        for rseries in RESISTORS:
            for rdrv in DRIVERS:
                work.append((rseries, rdrv, 100e-12, STEP / 2))
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_run_one, work):
            results.append(result)
    results.sort(key=lambda row: (row["kind"], row["rseries"], row["rdrv"], row["cap_f"], row["step"]))
    decision = _select(results)
    half = _half_problems(results, decision["choice"])
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "kind", "rseries", "rdrv", "cap_f", "step", "pin_a",
        "within_20ma", "within_8ma", "width_2v0", "width_0v8", "pulse_ok",
    ]
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            if row["step"] != STEP and not (
                decision["choice"] and row["rseries"] == decision["choice"]["rseries"] and row["cap_f"] == 100e-12
            ):
                continue
            writer.writerow(row)
    (EVIDENCE / "decision.json").write_text(json.dumps({"decision": decision, "half_step": half}, indent=2) + "\n")
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "half-step.txt").write_text("\n".join(half) + ("\n" if half else "half-step comparison passed\n"))
    lines = [
        "# Motor series resistor",
        "",
        "ESTIMATED. A 0 ohm driver is the stiff bound. A 65 ohm driver is the weak bound from VOH = VDD-1.3 V at 20 mA. Harness capacitance is assumed.",
        "",
        f"The 33 ohm control into the stiff driver sources {decision['control_short_a'] * 1e3:.1f} mA. The checker requires that current to exceed 20 mA.",
        "",
    ]
    choice = decision["choice"]
    if choice:
        lines.append(
            f"Smallest surveyed resistor that keeps a stiff-driver short at or below 20 mA, and at or below 8 mA when one exists, while a 1.25 µs pulse stays inside ±10% at the assumed 100 pF lead: {choice['rseries']} ohm."
        )
        lines.append(
            f"Stiff-driver short current {choice['stiff_short_a'] * 1e3:.2f} mA. Weak-driver short current {choice['weak_short_a'] * 1e3:.2f} mA."
        )
        if choice["ordinary"]:
            lines.append("That current is also at or below the 8 mA ordinary GPIO source current.")
        else:
            lines.append("That current is above the 8 mA ordinary GPIO source current and at or below the 20 mA absolute maximum.")
        for cap, label in ((470e-12, "470 pF"), (1e-9, "1 nF")):
            missed = [
                row for row in results
                if row["kind"] == "pulse" and row["step"] == STEP
                and row["rseries"] == choice["rseries"] and row["cap_f"] == cap
                and not row["pulse_ok"]
            ]
            if missed:
                lines.append(
                    f"At an assumed {label} lead this resistor misses the ±10% pulse window. That lead is not covered."
                )
    else:
        lines.append("No surveyed resistor kept the stiff-driver short at or below 20 mA and the 1.25 µs pulse inside ±10% at 100 pF and 470 pF.")
    lines.append("")
    (EVIDENCE / "README.md").write_text("\n".join(lines) + "\n")
    paths = [path for path in EVIDENCE.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(EVIDENCE, paths)
    print(json.dumps(decision, indent=2))
    for problem in half:
        print("HALF-STEP", problem)
    if not decision["control_detected"] or half:
        raise SystemExit(1)


def verify() -> None:
    check_manifest(EVIDENCE)
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    for row in saved:
        cap = float(row["cap_f"])
        header, traces = read_trace(EVIDENCE / row["case"])
        assert_valid(EVIDENCE / row["case"], traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, float(row["rseries"]), float(row["rdrv"]), None if cap == 0 else cap)
        if abs(fresh["pin_a"] - float(row["pin_a"])) > 1e-6:
            problems.append(f"{row['case']}: current drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} motor-series rows")


LEAD_CAPS = (50e-12, 75e-12, 100e-12, 150e-12, 220e-12, 330e-12, 470e-12, 680e-12, 1e-9)
LEAD_RESISTORS = (180, 220, 470)
LEAD_DIR = ROOT / "evidence" / "phase2" / "sim-review" / "motor-lead"


def _lead_jobs(step: float):
    work = [(33, 0.0, None, step)]
    for rseries in LEAD_RESISTORS:
        for rdrv in DRIVERS:
            work.append((rseries, rdrv, None, step))
            for cap in LEAD_CAPS:
                work.append((rseries, rdrv, cap, step))
    return work


def _run_lead_one(job):
    rseries, rdrv, cap, step = job
    name = _name("pulse" if cap else "short", rseries, rdrv, cap, step)
    case_dir = LEAD_DIR / name
    run_case(case_dir, netlist(rseries, rdrv, cap, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, rseries, rdrv, cap)
    result["case"] = name
    result["step"] = step
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2, default=str) + "\n")
    return result


def _max_passing_cap(results: list[dict], rseries: int) -> float | None:
    best = None
    for cap in LEAD_CAPS:
        rows = [
            row for row in results
            if row["kind"] == "pulse" and row["step"] == STEP
            and row["rseries"] == rseries and row["cap_f"] == cap
        ]
        if len(rows) == 2 and all(row["pulse_ok"] for row in rows):
            best = cap
    return best


def _lead_decision(results: list[dict]) -> dict:
    control = next(row for row in results if row["kind"] == "short" and row["rseries"] == 33 and row["rdrv"] == 0)
    by_r = {}
    for rseries in LEAD_RESISTORS:
        stiff = next(row for row in results if row["kind"] == "short" and row["rseries"] == rseries and row["rdrv"] == 0)
        by_r[rseries] = {
            "max_cap_f": _max_passing_cap(results, rseries),
            "stiff_short_a": stiff["pin_a"],
            "within_20ma": stiff["within_20ma"],
        }
    cap_470 = by_r[470]["max_cap_f"]
    longer = None
    if cap_470 is None or cap_470 < 470e-12:
        for rseries in (180, 220):
            if by_r[rseries]["max_cap_f"] is not None and by_r[rseries]["max_cap_f"] >= 470e-12 and by_r[rseries]["within_20ma"]:
                longer = rseries
                break
    return {
        "control_short_a": control["pin_a"],
        "control_detected": control["pin_a"] > PIN_ABSOLUTE,
        "resistors": {str(key): value for key, value in by_r.items()},
        "short_lead_ohm": 470,
        "short_lead_max_cap_f": cap_470,
        "longer_lead_ohm": longer,
    }


def _lead_half_problems(results: list[dict], cap: float | None) -> list[str]:
    if cap is None:
        return ["470 ohm has no passing lead, half-step not compared"]
    problems = []
    for rdrv, label in ((0.0, "stiff"), (65.0, "weak")):
        full = next(
            row for row in results
            if row["kind"] == "pulse" and row["rseries"] == 470 and row["rdrv"] == rdrv
            and row["cap_f"] == cap and row["step"] == STEP
        )
        half = next(
            row for row in results
            if row["kind"] == "pulse" and row["rseries"] == 470 and row["rdrv"] == rdrv
            and row["cap_f"] == cap and abs(row["step"] - STEP / 2) < 1e-15
        )
        if bool(full["pulse_ok"]) != bool(half["pulse_ok"]):
            problems.append(f"{label} pulse pass/fail changed at half step")
        delta = abs(float(full["width_2v0"]) - float(half["width_2v0"]))
        if delta > 5e-9:
            problems.append(f"{label} 2.0 V width moved {delta * 1e9:.1f} ns")
    return problems


def run_lead() -> None:
    work = _lead_jobs(STEP)
    first = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_run_lead_one, work):
            first.append(result)
    decision = _lead_decision(first)
    cap = decision["short_lead_max_cap_f"]
    half_rows = []
    if cap is not None:
        extra = [(470, rdrv, cap, STEP / 2) for rdrv in DRIVERS]
        with ThreadPoolExecutor(max_workers=2) as pool:
            for result in pool.map(_run_lead_one, extra):
                half_rows.append(result)
    results = first + half_rows
    half = _lead_half_problems(results, cap)
    LEAD_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "kind", "rseries", "rdrv", "cap_f", "step", "pin_a",
        "within_20ma", "within_8ma", "width_2v0", "width_0v8", "pulse_ok",
    ]
    with (LEAD_DIR / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in sorted(results, key=lambda item: (item["rseries"], item["rdrv"], item["cap_f"], item["step"])):
            writer.writerow(row)
    (LEAD_DIR / "decision.json").write_text(json.dumps({"decision": decision, "half_step": half}, indent=2) + "\n")
    (LEAD_DIR / "engine.txt").write_text(engine_version() + "\n")
    (LEAD_DIR / "half-step.txt").write_text("\n".join(half) + ("\n" if half else "half-step comparison passed\n"))
    lines = [
        "# ESC lead limit",
        "",
        "ESTIMATED. Capacitance stands in for lead length. Both the stiff pin and the 65 ohm weak pin must keep a 1.25 µs pulse inside ±10%.",
        "",
        f"The 33 ohm control into the stiff driver sources {decision['control_short_a'] * 1e3:.1f} mA and must exceed 20 mA.",
        "",
    ]
    if cap is None:
        lines.append("470 ohm does not keep the pulse inside ±10% at any surveyed lead from 50 pF to 1 nF.")
    else:
        lines.append(
            f"470 ohm keeps the pulse inside ±10% up to {cap * 1e12:.0f} pF. "
            f"Stiff-pin short current is {decision['resistors']['470']['stiff_short_a'] * 1e3:.2f} mA."
        )
    for rseries in (180, 220):
        info = decision["resistors"][str(rseries)]
        if info["max_cap_f"] is not None:
            lines.append(
                f"{rseries} ohm holds the pulse to {info['max_cap_f'] * 1e12:.0f} pF "
                f"with a stiff-pin short of {info['stiff_short_a'] * 1e3:.2f} mA."
            )
    longer = decision["longer_lead_ohm"]
    if longer:
        lines.append(f"{longer} ohm is the longer-lead part because it still covers 470 pF.")
    elif cap is not None and cap < 470e-12:
        lines.append("Neither 180 ohm nor 220 ohm covers a 470 pF lead for both pin bounds.")
    lines.append("")
    (LEAD_DIR / "README.md").write_text("\n".join(lines) + "\n")
    paths = [path for path in LEAD_DIR.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(LEAD_DIR, paths)
    print(json.dumps(decision, indent=2))
    for problem in half:
        print("HALF-STEP", problem)
    if not decision["control_detected"] or half:
        raise SystemExit(1)


def verify_lead() -> None:
    check_manifest(LEAD_DIR)
    with (LEAD_DIR / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    for row in saved:
        cap = float(row["cap_f"])
        header, traces = read_trace(LEAD_DIR / row["case"])
        assert_valid(LEAD_DIR / row["case"], traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, float(row["rseries"]), float(row["rdrv"]), None if cap == 0 else cap)
        if abs(fresh["pin_a"] - float(row["pin_a"])) > 1e-6:
            problems.append(f"{row['case']}: current drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} lead-limit rows")


if __name__ == "__main__":
    if "--verify-lead" in sys.argv:
        verify_lead()
    elif "--lead" in sys.argv:
        run_lead()
    elif "--verify" in sys.argv:
        verify()
    else:
        run_all()
