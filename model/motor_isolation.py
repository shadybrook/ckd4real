"""Diagnostic ngspice envelope for the Rev B motor-output isolation switch.

Behavioral TMUX1511: on resistance 4.5 ohm maximum, powered off-state leakage
100 nA, and powered-off leakage of 2 uA at 3.6 V. The MCU driver is the
stiffest resistance that still meets STM32H743 VOH = VDD-1.3 V at 20 mA,
which is 65 ohm, plus the fitted 33 ohm series resistor. A short current
above 20 mA is outside that absolute maximum.

This is not a DShot timing model and it is not a pin-for-pin build drawing.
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
EVIDENCE = ROOT / "evidence" / "phase2" / "sim-review" / "motor"
STOP = 0.0015
COMMAND_V = 0.8
PIN_CURRENT = 0.020
POWERED_OFF_MAX = 3.6

VECTORS = (
    "v(vdd)", "v(en)", "v(esc1)", "v(esc2)", "v(mcu1)", "i(Vsense)", "i(Vmeter)",
)


def _case(**kwargs):
    base = dict(
        vdd_mode="ramp",
        en_mode="low",
        mcu_mode="high",
        short=False,
        meter=False,
        stim=0.0,
        kind="operating",
    )
    base.update(kwargs)
    return base


CASES = {
    "default_off": _case(vdd_mode="steady", en_mode="low", mcu_mode="high"),
    "supply_ramp": _case(vdd_mode="ramp", en_mode="low", mcu_mode="high"),
    "driven_short": _case(vdd_mode="steady", en_mode="high", mcu_mode="high", short=True, kind="fault"),
    "unpowered_3v6": _case(vdd_mode="off", en_mode="low", mcu_mode="meter", meter=True, stim=3.6, kind="unpowered"),
    "stuck_enable": _case(vdd_mode="ramp", en_mode="stuck", mcu_mode="high", kind="control"),
    "unpowered_5v_control": _case(vdd_mode="off", en_mode="low", mcu_mode="meter", meter=True, stim=5.0, kind="rating_control"),
}

HALF = ("driven_short", "stuck_enable")


def _vdd(mode: str) -> str:
    if mode == "steady":
        return "PWL(0 0 50u 3.3 1.5m 3.3)"
    if mode == "ramp":
        return "PWL(0 0 500u 3.3 1.5m 3.3)"
    return "PWL(0 0 1.5m 0)"


def _en(mode: str) -> str:
    if mode == "high":
        return "Vgpio gpio 0 PWL(0 0 200u 3.3 1.5m 3.3)\nRgpio gpio en 100\n"
    if mode == "stuck":
        return "Vgpio gpio 0 PWL(0 0 100u 3.3 1.5m 3.3)\nRgpio gpio en 100\n"
    return "Rgpio en 0 100Meg\n"


def _mcu(mode: str) -> str:
    if mode == "meter":
        return "Vmeter mcu1 0 0\nVsense mcu1 mcu1s 0\nRmcu mcu1s sws1 33\n"
    if mode == "high":
        return (
            "Vdrv drv 0 PWL(0 0 100u 3.3 1.5m 3.3)\n"
            "Vsense drv drv2 0\nRdrv drv2 mcu1 65\nR33 mcu1 sws1 33\n"
            "Vmeter meter_nc 0 0\nRmeter meter_nc 0 1Meg\n"
        )
    return (
        "Vdrv drv 0 0\nVsense drv drv2 0\nRdrv drv2 mcu1 65\nR33 mcu1 sws1 33\n"
        "Vmeter meter_nc 0 0\nRmeter meter_nc 0 1Meg\n"
    )


def netlist(case: dict, step: float) -> str:
    short = ""
    if case["short"]:
        short = (
            "Vgate gate 0 PULSE(0 1 600u 1u 1u 1m 2m)\n"
            "Sshort esc1 0 gate 0 SHORT\n"
            ".model SHORT SW(Ron=0.05 Roff=1e12 Vt=0.5 Vh=0.02)\n"
        )
    return f"""* Rev B motor isolation envelope. ESTIMATED.
* TMUX1511 Ron 4.5 ohm max. Powered OFF leakage 100 nA. Powered-off leakage 2 uA at 3.6 V.
* Driver 65 ohm is VDD-1.3 V at 20 mA. Series resistor is 33 ohm. Pulldown is 100 kohm.
* Channel 2 is the witness. Channels 3 and 4 match channel 2 in this envelope.
Vdd vdd 0 {_vdd(case['vdd_mode'])}
{_en(case['en_mode'])}
R70 en 0 100k
Rsel en 0 6Meg
{_mcu(case['mcu_mode'])}
* Witness driver held low.
Vdrv2 drv2b 0 0
Rdrv2 drv2b mcu2 65
R33b mcu2 sws2 33
Bon on 0 V=0.5*(1+tanh((v(vdd)-1.5)/0.05))*0.5*(1+tanh((v(en)-1.0)/0.05))
* Powered-off leakage uses the 2 uA / 3.6 V datasheet maximum. Powered OFF leakage is 100 nA.
Bsw1 sws1 swd1 I=(v(sws1)-v(swd1))*(v(on)/4.5 + (1-v(on))*(v(vdd)<0.5 ? 2e-6/3.6 : 100e-9/3.3))
Vsw1 swd1 esc1 0
Bsw2 sws2 swd2 I=(v(sws2)-v(swd2))*(v(on)/4.5 + (1-v(on))*(v(vdd)<0.5 ? 2e-6/3.6 : 100e-9/3.3))
Vsw2 swd2 esc2 0
Rpd1 esc1 0 100k
Rpd2 esc2 0 100k
Cesc1 esc1 0 15p
Cesc2 esc2 0 15p
{short}
* Powered-off stimulus. Open when the case is powered.
Vstim stim 0 {case['stim'] if case['meter'] else 0}
Rstim stim esc1 {1 if case['meter'] else '1G'}
.ic v(esc1)=0 v(esc2)=0 v(on)=0
.control
set wr_vecnames
set wr_singlescale
set noaskquit
tran {step:.8g} {STOP:.8g} 0 {step:.8g} uic
wrdata trace.txt {" ".join(VECTORS)}
quit
.endc
.end
"""


def _energy(times, current) -> float:
    total = 0.0
    for earlier, later, left, right in zip(times, times[1:], current, current[1:]):
        dt = later - earlier
        mean = 0.5 * (left + right)
        total += 33.0 * mean * mean * dt
    return total


def metrics_for(header, rows, case: dict) -> dict:
    times = column(header, rows, "time")
    esc1 = column(header, rows, "v(esc1)")
    esc2 = column(header, rows, "v(esc2)")
    pin = [abs(value) for value in column(header, rows, "i(Vsense)")]
    leak = [abs(value) for value in column(header, rows, "i(Vmeter)")]
    esc1_max, esc2_max = max(esc1), max(esc2)
    pin_max = max(pin)
    if case["meter"]:
        # The meter is the datasheet ammeter. Vsense is in series with it.
        leak_max = max(pin) if max(pin) > 0 else max(leak)
    else:
        leak_max = 0.0
    command_safe = esc1_max <= COMMAND_V and esc2_max <= COMMAND_V
    pin_ok = pin_max <= PIN_CURRENT
    rating_ok = case["stim"] <= POWERED_OFF_MAX
    if case["kind"] == "control":
        detected = not command_safe
        outcome = "control_detected" if detected else "control_missed"
    elif case["kind"] == "rating_control":
        detected = not rating_ok
        outcome = "control_detected" if detected else "control_missed"
    elif case["kind"] == "fault":
        # The short must collapse the commanded line, spare the witness, and exceed 20 mA.
        collapsed = min(value for time, value in zip(times, esc1) if time >= 700e-6) < 0.2
        outcome = "pass" if (not pin_ok) and esc2_max <= COMMAND_V and collapsed else "fail"
    elif case["kind"] == "unpowered":
        outcome = "pass" if rating_ok and leak_max <= 2.2e-6 else "fail"
    else:
        outcome = "pass" if command_safe and pin_ok else "fail"
    return {
        "kind": case["kind"],
        "outcome": outcome,
        "esc1_max": esc1_max,
        "esc1_late": min(value for time, value in zip(times, esc1) if time >= 700e-6),
        "esc2_max": esc2_max,
        "pin_a": pin_max,
        "leak_a": leak_max,
        "command_safe": command_safe,
        "pin_ok": pin_ok,
        "fault_energy_j": _energy(times, pin) if case["short"] else 0.0,
    }


def _jobs(only: str | None):
    jobs = []
    for name, case in CASES.items():
        jobs.append((name, case, 1e-6))
        if name in HALF:
            jobs.append((f"{name}_half", case, 0.5e-6))
    if only:
        jobs = [job for job in jobs if job[0] == only or job[0] == f"{only}_half"]
    return jobs


def _run_one(job):
    name, case, step = job
    case_dir = EVIDENCE / name
    run_case(case_dir, netlist(case, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, case)
    result["case"] = name
    result["step"] = step
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def _half_problems(results: dict[str, dict]) -> list[str]:
    problems = []
    for name in HALF:
        half = f"{name}_half"
        if name not in results or half not in results:
            continue
        if results[name]["outcome"] != results[half]["outcome"]:
            problems.append(f"{name}: outcome changed at half step")
        for key in ("esc1_max", "esc2_max"):
            delta = abs(results[name][key] - results[half][key])
            if delta > 0.005:
                problems.append(f"{name}: {key} moved {delta * 1e3:.2f} mV")
    return problems


def _write(results: list[dict]) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "step", "kind", "outcome", "esc1_max", "esc1_late", "esc2_max",
        "pin_a", "leak_a", "command_safe", "pin_ok", "fault_energy_j",
    ]
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            writer.writerow(row)
    problems = _half_problems({row["case"]: row for row in results})
    (EVIDENCE / "half-step.txt").write_text(
        "\n".join(problems) + ("\n" if problems else "half-step comparisons passed\n")
    )
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "README.md").write_text(
        "# Motor isolation envelope\n\n"
        "ESTIMATED. Default-off and the supply ramp must keep both ESC pins at or below 0.8 V "
        "while the MCU pin is driven high. The driven short is required to exceed the 20 mA "
        "STM32H743 per-pin absolute maximum; that is the finding, not a pass of the pin. "
        "The stuck-enable control must produce a pin above 0.8 V. The 5 V powered-off control "
        "is outside the 3.6 V rating. The model does not invent a breakdown current above 3.6 V.\n\n"
        "R70 is assumed to be 100 kohm because the capture is not in this checkout. "
        "The TMUX1511 internal select pulldown is 6 Mohm. Channels 3 and 4 are copies of the witness.\n"
    )
    if problems or any(row["outcome"] in {"control_missed", "fail"} for row in results):
        raise SystemExit(1)


def _manifest() -> None:
    paths = [path for path in EVIDENCE.rglob("*") if path.is_file() and path.name != "SHA256SUMS"]
    write_manifest(EVIDENCE, paths)


def run_all(only: str | None = None) -> None:
    jobs = _jobs(only)
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_run_one, jobs):
            results.append(result)
            print(
                f"{result['case']}: {result['outcome']} "
                f"esc1={result['esc1_max']:.3f} esc2={result['esc2_max']:.3f} "
                f"pin={result['pin_a']*1e3:.2f} mA"
            )
    if only:
        return
    results.sort(key=lambda item: item["case"])
    _write(results)
    _manifest()


def verify() -> None:
    check_manifest(EVIDENCE)
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    problems = []
    for row in saved:
        case = CASES[row["case"].removesuffix("_half")]
        header, rows = read_trace(EVIDENCE / row["case"])
        assert_valid(EVIDENCE / row["case"], rows, STOP, float(row["step"]))
        fresh = metrics_for(header, rows, case)
        if fresh["outcome"] != row["outcome"]:
            problems.append(f"{row['case']}: outcome drifted")
        if abs(fresh["esc1_max"] - float(row["esc1_max"])) > 1e-6:
            problems.append(f"{row['case']}: esc1 drifted")
        if abs(fresh["pin_a"] - float(row["pin_a"])) > 1e-9:
            problems.append(f"{row['case']}: pin current drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} motor cases against saved traces")


if __name__ == "__main__":
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    if "--verify" in sys.argv:
        verify()
    else:
        run_all(only)
