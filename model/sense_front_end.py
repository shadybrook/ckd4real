"""Diagnostic ngspice envelope for the Rev B battery and current sense front end.

Behavioral model of the divider, BAV199S bias, and ADG7421F fault switch.
The PESD30VL1BLS standoff is 30 V, so a 25.2 V DC source does not conduct it.
This is not a vendor macromodel. The phase-2 sense_bounds.py script is not in
this checkout. Comparison uses the ranges saved in that review.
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
EVIDENCE = ROOT / "evidence" / "phase2" / "sim-review" / "sense"
STOP = 0.005
ADC_ABS_MAX = 4.0
ADC_ABS_MIN = -0.3
RAIL_MIN = -0.3

# Ranges saved from the phase-2 resistor sweep, not re-derived here.
PUBLISHED = {
    "battery_s": (0.160, 2.022),
    "battery_adc": (0.152, 1.934),
    "battery_gain": 0.06615,
    "battery_offset": 0.204,
    "esc_s": (0.167, 2.078),
    "esc_adc": (0.159, 1.987),
    "esc_gain": 0.5188,
    "esc_offset": 0.214,
    "passive_s1": 2.068,
    "passive_s2": 16.311,
}


def _case(**kwargs):
    base = dict(
        vbat=0.0,
        vesc=0.0,
        vdd=3.3,
        ven=3.3,
        powered=True,
        force_on=False,
        defeat_source=False,
        cap=100e-9,
        kind="operating",
    )
    base.update(kwargs)
    return base


CASES = {
    "batt_0": _case(),
    "batt_25": _case(vbat=25.2),
    "batt_25_vdd_low": _case(vbat=25.2, vdd=3.185),
    "batt_25_vdd_high": _case(vbat=25.2, vdd=3.415),
    "batt_0_vdd_low": _case(vdd=3.185),
    "esc_0": _case(),
    "esc_3v3": _case(vesc=3.3),
    "esc_3v3_vdd_low": _case(vesc=3.3, vdd=3.185),
    "disabled_batt_25": _case(vbat=25.2, ven=0.0, kind="disabled"),
    "fault_batt_neg": _case(vbat=-25.2, kind="fault"),
    "fault_esc_pos": _case(vesc=25.2, kind="fault"),
    "fault_esc_neg": _case(vesc=-25.2, kind="fault"),
    "unpowered_batt_neg": _case(vbat=-25.2, powered=False, kind="unpowered"),
    "unpowered_esc_pos": _case(vesc=25.2, powered=False, kind="unpowered"),
    "unpowered_esc_neg": _case(vesc=-25.2, powered=False, kind="unpowered"),
    "adc_overvoltage_control": _case(force_on=True, defeat_source=True, kind="control"),
}

HALF = ("fault_esc_pos", "unpowered_batt_neg", "adc_overvoltage_control")

VECTORS = (
    "v(vbat)", "v(s1)", "v(adc1)", "v(vesc)", "v(s2)", "v(adc2)",
    "v(vdd)", "v(ff)", "v(en)",
)


def netlist(case: dict, step: float) -> str:
    if case["powered"]:
        supply = f"Vdd vdd 0 {case['vdd']}\nVen en 0 {case['ven']}\n"
    else:
        supply = "* Unpowered rail. R58 is the 1 kohm bleeder.\n"
    if case["defeat_source"]:
        esc_source = "Vforce force 0 5\nRforce force s2 100\nVesc vesc 0 0\n"
        gate2 = "Bg2 g2 0 V=1\n"
    else:
        esc_source = f"Vesc vesc 0 {case['vesc']}\n"
        gate2 = "Bg2 g2 0 V=v(enok)*0.5*(1-tanh((v(fd2)-0.5)/0.02))\n"
    if case["force_on"] and not case["defeat_source"]:
        gate1 = "Bg1 g1 0 V=1\n"
    else:
        gate1 = "Bg1 g1 0 V=v(enok)*0.5*(1-tanh((v(fd1)-0.5)/0.02))\n"
    return f"""* Rev B sense front end. ESTIMATED behavioral envelope.
* ADG7421F fault trip is VT = 0.1 V beyond the rails. Ron = 23 ohm, the 125 C maximum.
* Fault response delay is the 1.8 us positive maximum into the 1.8 nF * 1 kohm filter.
* Divider: 56.2k + 56.2k over 10k, and 15k over 27.4k. Bias is BAV199S through 100k.
{supply}
R58 vdd 0 1k
R56 en 0 100k
C45 vdd 0 100n
Vbat vbat 0 PWL(0 0 1u {case['vbat']} {STOP} {case['vbat']})
R45 vbat midb 56.2k
R46 midb s1 56.2k
R47 s1 0 10k
Dbias1 vdd nb BAV199
R48 nb s1 100k
{esc_source}
R49 vesc s2 15k
R50 s2 0 27.4k
Dbias2 vdd ne BAV199
R51 ne s2 100k
.model BAV199 D(Is=1e-14 N=1 Rs=5)
Benok enok 0 V=0.5*(1+tanh((v(en)-1.3)/0.02))
Bf1 f1 0 V=0.5*(1+tanh((v(s1)-(v(vdd)+0.1))/0.01))+0.5*(1+tanh((-(v(s1)+0.1))/0.01))
Bf2 f2 0 V=0.5*(1+tanh((v(s2)-(v(vdd)+0.1))/0.01))+0.5*(1+tanh((-(v(s2)+0.1))/0.01))
Rd1 f1 fd1 1k
Cd1 fd1 0 1.8n
Rd2 f2 fd2 1k
Cd2 fd2 0 1.8n
{gate1}{gate2}
Bsw1 s1 d1 I=(v(s1)-v(d1))*max(v(g1),0)/23
Bsw2 s2 d2 I=(v(s2)-v(d2))*max(v(g2),0)/23
R52 d1 adc1 4.7k
R54 adc1 0 100k
C46 adc1 0 {case['cap']:.8g}
R53 d2 adc2 4.7k
R55 adc2 0 100k
C47 adc2 0 {case['cap']:.8g}
R57 vdd ff 10k
Bor fault 0 V=max(v(fd1), v(fd2))
Sff ff 0 fault 0 FFSW
.model FFSW SW(Vt=0.5 Ron=200 Roff=1G Vh=0.02)
.ic v(s1)=0 v(s2)=0 v(adc1)=0 v(adc2)=0 v(fd1)=0 v(fd2)=0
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


def _tail(times, values, start):
    selected = [value for time, value in zip(times, values) if time >= start]
    return selected[-1] if selected else values[-1]


def _limit(value: float, vdd: float) -> bool:
    ceiling = min(vdd + 0.3, ADC_ABS_MAX) if vdd > 0.5 else ADC_ABS_MAX
    return ADC_ABS_MIN <= value <= ceiling


def metrics_for(header, rows, case: dict) -> dict:
    times = column(header, rows, "time")
    s1 = column(header, rows, "v(s1)")
    adc1 = column(header, rows, "v(adc1)")
    s2 = column(header, rows, "v(s2)")
    adc2 = column(header, rows, "v(adc2)")
    vdd = column(header, rows, "v(vdd)")
    ff = column(header, rows, "v(ff)")
    end = STOP - 200e-6
    s1_end, s2_end = _tail(times, s1, end), _tail(times, s2, end)
    a1_end, a2_end = _tail(times, adc1, end), _tail(times, adc2, end)
    vdd_end, ff_end = _tail(times, vdd, end), _tail(times, ff, end)
    a1_peak, a2_peak = max(adc1, key=abs), max(adc2, key=abs)
    vdd_min = min(vdd)
    within = _limit(a1_peak, vdd_end) and _limit(a2_peak, vdd_end) and vdd_min >= RAIL_MIN
    if case["kind"] == "control":
        detected = abs(a1_peak) > ADC_ABS_MAX or abs(a2_peak) > ADC_ABS_MAX or a1_end > ADC_ABS_MAX or a2_end > ADC_ABS_MAX
        outcome = "control_detected" if detected else "control_missed"
        within = False
    elif case["kind"] == "disabled":
        quiet = abs(a1_end) < 0.05 and abs(a2_end) < 0.05
        outcome = "pass" if quiet and within else "fail"
    elif case["kind"] == "fault":
        flagged = ff_end < 0.4
        outcome = "pass" if within and flagged else "fail"
    elif case["kind"] == "unpowered":
        outcome = "pass" if within else "fail"
    else:
        flagged = ff_end > 2.0
        outcome = "pass" if within and flagged else "fail"
    return {
        "kind": case["kind"],
        "outcome": outcome,
        "s1_end": s1_end,
        "s2_end": s2_end,
        "adc1_end": a1_end,
        "adc2_end": a2_end,
        "adc1_peak": a1_peak,
        "adc2_peak": a2_peak,
        "vdd_end": vdd_end,
        "vdd_min": vdd_min,
        "ff_end": ff_end,
        "within_abs": within if case["kind"] != "control" else False,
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


def _comparison(results: dict[str, dict]) -> list[str]:
    lines = []
    batt0, batt25 = results["batt_0"], results["batt_25"]
    esc0, esc33 = results["esc_0"], results["esc_3v3"]
    gain_b = (batt25["s1_end"] - batt0["s1_end"]) / 25.2
    gain_e = (esc33["s2_end"] - esc0["s2_end"]) / 3.3
    lines.append("quantity,ngspice,published,inside_published_range")
    pairs = [
        ("battery_0V_S", batt0["s1_end"], PUBLISHED["battery_s"]),
        ("battery_25V_S", batt25["s1_end"], PUBLISHED["battery_s"]),
        ("battery_0V_ADC", batt0["adc1_end"], PUBLISHED["battery_adc"]),
        ("battery_25V_ADC", batt25["adc1_end"], PUBLISHED["battery_adc"]),
        ("esc_0V_S", esc0["s2_end"], PUBLISHED["esc_s"]),
        ("esc_3v3_S", esc33["s2_end"], PUBLISHED["esc_s"]),
        ("esc_0V_ADC", esc0["adc2_end"], PUBLISHED["esc_adc"]),
        ("esc_3v3_ADC", esc33["adc2_end"], PUBLISHED["esc_adc"]),
    ]
    for name, value, bounds in pairs:
        inside = bounds[0] <= value <= bounds[1]
        lines.append(f"{name},{value:.6f},{bounds[0]}..{bounds[1]},{inside}")
    lines.append(
        f"battery_gain,{gain_b:.6f},{PUBLISHED['battery_gain']},"
        f"{abs(gain_b - PUBLISHED['battery_gain']) / PUBLISHED['battery_gain'] <= 0.10}"
    )
    lines.append(
        f"battery_offset,{batt0['s1_end']:.6f},{PUBLISHED['battery_offset']},"
        f"{abs(batt0['s1_end'] - PUBLISHED['battery_offset']) <= 0.05}"
    )
    lines.append(
        f"esc_gain,{gain_e:.6f},{PUBLISHED['esc_gain']},"
        f"{abs(gain_e - PUBLISHED['esc_gain']) / PUBLISHED['esc_gain'] <= 0.10}"
    )
    lines.append(
        f"esc_offset,{esc0['s2_end']:.6f},{PUBLISHED['esc_offset']},"
        f"{abs(esc0['s2_end'] - PUBLISHED['esc_offset']) <= 0.05}"
    )
    lines.append(
        f"passive_s1_at_25v,{batt25['s1_end']:.6f},{PUBLISHED['passive_s1']},"
        f"{abs(batt25['s1_end'] - PUBLISHED['passive_s1']) / PUBLISHED['passive_s1'] <= 0.10}"
    )
    # Unpowered and fault rows are not part of the gain table.
    return lines


def _half_problems(results: dict[str, dict]) -> list[str]:
    problems = []
    for name in HALF:
        half = f"{name}_half"
        if name not in results or half not in results:
            continue
        if results[name]["outcome"] != results[half]["outcome"]:
            problems.append(f"{name}: outcome changed at half step")
        for key in ("adc1_peak", "adc2_peak", "adc1_end", "adc2_end", "vdd_min"):
            delta = abs(results[name][key] - results[half][key])
            if delta > 0.005:
                problems.append(f"{name}: {key} moved {delta * 1e3:.2f} mV")
    return problems


def _write(results: list[dict]) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "step", "kind", "outcome", "s1_end", "adc1_end", "adc1_peak",
        "s2_end", "adc2_end", "adc2_peak", "vdd_end", "vdd_min", "ff_end",
    ]
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            writer.writerow(row)
    by_name = {row["case"]: row for row in results}
    (EVIDENCE / "comparison.csv").write_text("\n".join(_comparison(by_name)) + "\n")
    problems = _half_problems(by_name)
    (EVIDENCE / "half-step.txt").write_text(
        "\n".join(problems) + ("\n" if problems else "half-step comparisons passed\n")
    )
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    (EVIDENCE / "README.md").write_text(
        "# Sense front-end envelope\n\n"
        "ESTIMATED. The published columns in comparison.csv are the ranges saved "
        "from the phase-2 resistor sweep. sense_bounds.py is not in this checkout, "
        "so this campaign does not re-execute that script. A 10 percent gain "
        "disagreement means the two descriptions are not the same circuit yet.\n\n"
        "ADC absolute window used here: -0.3 V to the lesser of 4.0 V and VDD+0.3 V. "
        "The 30 V TVS standoff does not conduct at 25.2 V, so it is not in the netlist.\n"
    )
    if problems or any(row["outcome"] == "control_missed" for row in results):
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
                f"adc1={result['adc1_end']:.3f} adc2={result['adc2_end']:.3f} "
                f"vdd_min={result['vdd_min']:.3f}"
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
        for key in ("adc1_end", "adc2_end", "vdd_min"):
            if abs(fresh[key] - float(row[key])) > 1e-6:
                problems.append(f"{row['case']}: {key} drifted")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} sense cases against saved traces")


if __name__ == "__main__":
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    if "--verify" in sys.argv:
        verify()
    else:
        run_all(only)
