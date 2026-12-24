"""Diagnostic ngspice envelope for the Rev B accessory buck-boost and core LDO.

This is a behavioral envelope of the TPS630701, two TPS2553 port switches,
the LM66100 reservoir diode, and the AP7361C-33. It is not a vendor macromodel
and it is not a construction drawing. Results are ESTIMATED.

The development study in the Rev B power model is left untouched. This file
does not read or write that evidence.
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
EVIDENCE = ROOT / "evidence" / "phase2" / "sim-review" / "accessory"
STOP = 0.018
EVENT = 0.008
CORE_LO = 3.185
CORE_HI = 3.415
PORT_LO = 4.80
PORT_HI = 5.10
GYRO_LO = 3.15
GYRO_HI = 3.415
AMBIENT_C = 70.0
THETA_UDFN = 70.0
THETA_SOT = 110.0
TJ_LIMIT_C = 125.0
HALF_STEP_TOL_V = 0.005

# Shared assumptions, also printed into every netlist.
# Buck-boost: TPS630701 forced PWM, DC window +/-1% (datasheet).
# Cout 47 uF is the datasheet typical; 22.5 uF is 15 x 1.5 uH minimum effective.
# Loop time constant is ASSUMED. The 20 us case is a slow bound, not the primary gate.
# TPS2553 DBV Ron 85 mOhm typical, 135 mOhm max over temperature.
# Short uses the 88.7 kOhm ILIM maximum, 342.3 mA, so the sibling sees the heavier fault.
# Efficiency 80% is the Rev B design assumption, not the 95% datasheet peak.
# Reservoir 264 uF is 330 uF reduced 20%, carried from the development envelope.
# Isolator 0.28 ohm is the development composite bound. 0.079 ohm is LM66100 typical at 5 V.
# LDO dropout 140 mV is the AP7361C maximum at 300 mA for a 3.3 V output.
# Core targets 3.300 V and the +/-1% datasheet window.


def _case(**kwargs):
    base = dict(
        vin=5.00,
        vset=5.00,
        core_v=3.300,
        path=0.14,
        cout=47e-6,
        tau=5e-6,
        ron=0.085,
        ilim=0.3423,
        reservoir=264e-6,
        esr=0.13,
        isol_r=0.28,
        ldo_drop=0.140,
        rise=0.0003,
        dip=0.0,
        dip_v=4.10,
        port=0.20,
        port_on=0.002,
        short=False,
        defeat=False,
        load=0.34,
        kind="primary",
    )
    base.update(kwargs)
    return base


CASES = {
    "steady_nominal": _case(),
    "steady_low": _case(
        vin=4.90, vset=4.95, core_v=3.267, path=0.22, cout=22.5e-6,
        ron=0.135, esr=0.27, isol_r=0.28,
    ),
    "steady_heat": _case(vin=5.10, vset=5.05, isol_r=0.079, path=0.14),
    "cold_start": _case(vin=4.90, rise=0.004, port_on=0.006),
    "warm_start": _case(
        vin=5.10, vset=4.95, core_v=3.285, rise=0.004, cout=22.5e-6,
        esr=0.27, ron=0.135, port_on=0.006,
    ),
    "load_step": _case(port_on=EVENT),
    "load_step_mincap": _case(port_on=EVENT, cout=22.5e-6, vset=4.95, ron=0.135),
    "load_step_slow_bound": _case(
        port_on=EVENT, cout=22.5e-6, vset=4.95, ron=0.135, tau=20e-6, kind="bound",
    ),
    "dip_200us": _case(
        vin=4.90, vset=4.95, core_v=3.267, path=0.22, cout=22.5e-6,
        ron=0.135, esr=0.27, isol_r=0.28, dip=0.0002,
    ),
    "dip_650us": _case(
        vin=4.90, vset=4.95, core_v=3.267, path=0.22, cout=22.5e-6,
        ron=0.135, esr=0.27, isol_r=0.28, dip=0.00065,
    ),
    "port_short": _case(short=True, kind="fault"),
    "regulator_defeated": _case(
        vin=4.90, vset=4.95, path=0.22, dip=0.00065, defeat=True, kind="control",
    ),
}

HALF_PAIRS = (
    ("dip_650us", "dip_650us_half"),
    ("load_step_mincap", "load_step_mincap_half"),
    ("port_short", "port_short_half"),
    ("steady_low", "steady_low_half"),
)

VECTORS = (
    "v(vin)",
    "v(vout)",
    "v(prx)",
    "v(pgnss)",
    "v(res)",
    "v(ldos)",
    "v(core)",
    "v(gyro)",
    "i(Vldo)",
    "i(Vcharge)",
    "i(Vbuck)",
    "i(Vbec)",
    "i(Vrx)",
    "i(Vgnss)",
)


def _pwl(points: list[tuple[float, float]]) -> str:
    ordered = [points[0]]
    for time, value in points[1:]:
        if time <= ordered[-1][0]:
            time = ordered[-1][0] + 1e-7
        ordered.append((time, value))
    body = " ".join(f"{time:.8g} {value:.8g}" for time, value in ordered)
    return f"PWL(0 0 {body})" if ordered[0][0] != 0 else f"PWL({body})"


def vin_pwl(case: dict) -> str:
    vin = case["vin"]
    rise = case["rise"]
    points = [(0.0, 0.0), (rise, vin), (EVENT, vin)]
    if case["dip"]:
        start = EVENT
        points = [
            (0.0, 0.0),
            (rise, vin),
            (start, vin),
            (start + 5e-6, case["dip_v"]),
            (start + case["dip"], case["dip_v"]),
            (start + case["dip"] + 5e-6, vin),
        ]
    points.append((STOP, vin))
    return _pwl(points)


def netlist(case: dict, step: float) -> str:
    tau = case["tau"]
    filt_c = tau / 1000.0
    port_on = case["port_on"]
    if case["short"]:
        port_rx = (
            "Vgate gate 0 PULSE(0 1 0.008 1u 1u 0.01 1)\n"
            "Sshort prx 0 gate 0 SHORT\n"
            ".model SHORT SW(Ron=0.05 Roff=1e12 Vt=0.5 Vh=0.02)\n"
        )
    else:
        port_rx = (
            f"Brx prx 0 I={case['port']}*u(time-{port_on:.8g})"
            f"*min(1,max(0,v(prx)))\n"
        )
    if case["defeat"]:
        regulator = (
            "* Defeated control: the buck-boost is a 50 mohm connection, not a regulator.\n"
            "Rdefeat vin vout 0.05\n"
            "Rifilt ifilt 0 1Meg\n"
            "Cifilt ifilt 0 1n\n"
            "Vbuck vout voutm 0\n"
        )
    else:
        regulator = f"""* Averaged forced-PWM envelope. tau={tau:.3g} s. Not a switched macromodel.
Bvref vref 0 V={case['vset']}
Braw iraw 0 V=max(0, min(v(vout)>4.5 ? 2 : 1, (v(vref)-v(vout))/0.02))
Rfilt iraw ifilt 1k
Cfilt ifilt 0 {filt_c:.8g}
Bout 0 voutm I=max(0, v(ifilt))
Vbuck vout voutm 0
"""
    text = f"""* Rev B accessory and core envelope. ESTIMATED behavioral model.
* ngspice maximum timestep {step:.8g} s. Stop {STOP:.8g} s.
* TPS630701 DC setpoint {case['vset']} V. Cout {case['cout']:.8g} F.
* TPS2553 Ron {case['ron']} ohm, current ceiling {case['ilim']} A.
* Reservoir {case['reservoir']:.8g} F, ESR {case['esr']} ohm, isolator {case['isol_r']} ohm.
* AP7361C target {case['core_v']} V, dropout ceiling {case['ldo_drop']} V.
* Efficiency 0.80 is an assumption. Reference thetaJA is not this PCB.
Vac envelope 0 {vin_pwl(case)}
* BEC clamp behind the development path resistance. A model input, not a fuse rating.
Bbec 0 vsrc I=max(-{case.get('bec_a', 2):.8g}, min({case.get('bec_a', 2):.8g}, (v(envelope)-v(vin))/{case['path']}))
Vbec vsrc vin 0
Cin vin 0 10u
{regulator}
Cout vout 0 {case['cout']:.8g}
* Receiver and GNSS switches. One-way current, independent limits.
Bswr vout swr I=max(0, min({case['ilim']}, (v(vout)-v(swr))/{case['ron']}))
Vrx swr prx 0
Bswg vout swg I=max(0, min({case['ilim']}, (v(vout)-v(swg))/{case['ron']}))
Vgnss swg pgnss 0
Rbleedr prx 0 1Meg
Rbleedg pgnss 0 1Meg
{port_rx}
Bgnss pgnss 0 I={case['port']}*u(time-{case['port_on']:.8g})*min(1,max(0,v(pgnss)))
* Ideal-diode charge path. The bulk capacitor sits on the reservoir node.
Biso vchg res I=max(0, min(1, (v(vin)-v(res)-0.012)/{case['isol_r']}))
Vcharge vin vchg 0
Cres res 0 {case['reservoir']:.8g}
* Capacitor ESR is in series with the LDO input so a load transient drops the LDO input.
Resr res ldos {case['esr']}
Clds ldos 0 1u
* LDO pass envelope. Input current is drawn from the reservoir.
* The 5 mohm term is a stiff loop, not the pass-element resistance.
Bldo ldos ldop I=max(0, min(1, (min({case['core_v']}, v(ldos)-{case['ldo_drop']})-v(core))/0.005))
Vldo ldop core 0
Ccore core 0 4.7u
Bload core 0 I=(0.12+({case['load']}-0.12)*u(time-0.006))*min(1,max(0,v(core)/2.6))
Rimu core gyro 4.7
Cimu gyro 0 3.4u
Bimu gyro 0 I=0.003*min(1,max(0,v(gyro)))
* Buck input current from output power and the assumed efficiency, plus 1 mA quiescent.
Bdraw vin 0 I={0 if case['defeat'] else 1}*(v(vout)*max(v(ifilt),0)/(0.80*max(v(vin),0.5))+0.001)
.ic v(vout)=0 v(ifilt)=0 v(prx)=0 v(pgnss)=0 v(res)=0 v(ldos)=0 v(core)=0 v(gyro)=0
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
    return text


def _window_hold(times, values, lo, hi, t_from, t_to) -> tuple[bool, float, float]:
    selected = [value for time, value in zip(times, values) if t_from <= time <= t_to]
    if not selected:
        return False, math_nan(), math_nan()
    return (
        all(lo <= value <= hi for value in selected),
        min(selected),
        max(selected),
    )


def math_nan() -> float:
    return float("nan")


def _entered(times, values, lo, hi, deadline: float) -> float | None:
    hold = 200e-6
    for index, time in enumerate(times):
        if time > deadline:
            break
        if not (lo <= values[index] <= hi):
            continue
        end = time + hold
        if all(
            lo <= value <= hi
            for sample, value in zip(times, values)
            if time <= sample <= end
        ):
            return time
    return None


def metrics_for(header, rows, case: dict) -> dict:
    times = column(header, rows, "time")
    vin = column(header, rows, "v(vin)")
    vout = column(header, rows, "v(vout)")
    prx = column(header, rows, "v(prx)")
    pgnss = column(header, rows, "v(pgnss)")
    res = column(header, rows, "v(res)")
    ldos = column(header, rows, "v(ldos)")
    core = column(header, rows, "v(core)")
    gyro = column(header, rows, "v(gyro)")
    i_ldo = column(header, rows, "i(Vldo)")
    i_charge = column(header, rows, "i(Vcharge)")
    i_buck = column(header, rows, "i(Vbuck)")
    i_bec = column(header, rows, "i(Vbec)")
    i_rx = [abs(value) for value in column(header, rows, "i(Vrx)")]
    i_gnss = [abs(value) for value in column(header, rows, "i(Vgnss)")]

    core_t = _entered(times, core, CORE_LO, CORE_HI, EVENT)
    rx_t = _entered(times, prx, PORT_LO, PORT_HI, EVENT + 0.001)
    gnss_t = _entered(times, pgnss, PORT_LO, PORT_HI, EVENT + 0.001)
    core_ok, _, _ = (
        _window_hold(times, core, CORE_LO, CORE_HI, core_t, STOP)
        if core_t is not None
        else (False, min(core), max(core))
    )
    gnss_ok, _, _ = (
        _window_hold(times, pgnss, PORT_LO, PORT_HI, gnss_t, STOP)
        if gnss_t is not None
        else (False, min(pgnss), max(pgnss))
    )
    # Report the minimum after 7 ms so the startup crossing is not the headline.
    core_report = max(core_t or 0.0, 0.007)
    port_report = 0.007
    _, core_min, core_max = _window_hold(times, core, CORE_LO, CORE_HI, core_report, STOP) if any(0.007 <= time <= STOP for time in times) else (False, min(core), max(core))
    if core_min != core_min:  # NaN when the window is empty
        core_min, core_max = min(core), max(core)
    _, gnss_min, gnss_max = _window_hold(times, pgnss, PORT_LO, PORT_HI, port_report, STOP)
    if gnss_min != gnss_min:
        gnss_min, gnss_max = min(pgnss), max(pgnss)
    if case["short"]:
        after = [value for time, value in zip(times, prx) if time >= EVENT + 100e-6]
        rx_collapsed = bool(after) and min(after) < 1.0
        rx_ok = rx_collapsed
        rx_min = min(after) if after else min(prx)
        rx_max = max(prx)
    elif case["defeat"]:
        _, rx_min, rx_max = _window_hold(times, prx, PORT_LO, PORT_HI, 0.007, STOP)
        detected = any(
            value < PORT_LO or value > PORT_HI
            for time, value in list(zip(times, prx)) + list(zip(times, pgnss))
            if time >= 0.007
        )
    else:
        rx_ok, _, _ = (
            _window_hold(times, prx, PORT_LO, PORT_HI, rx_t, STOP)
            if rx_t is not None
            else (False, min(prx), max(prx))
        )
        _, rx_min, rx_max = _window_hold(times, prx, PORT_LO, PORT_HI, 0.007, STOP)
        detected = False

    if case["defeat"]:
        ports_pass = False
    elif case["short"]:
        ports_pass = bool(rx_ok and gnss_ok)
        detected = False
    else:
        ports_pass = bool(rx_ok and gnss_ok and rx_t is not None and gnss_t is not None)
        detected = False

    gyro_samples = [value for time, value in zip(times, gyro) if time >= 0.007]
    gyro_min = min(gyro_samples) if gyro_samples else min(gyro)
    gyro_ok = bool(gyro_samples) and all(GYRO_LO <= value <= GYRO_HI for value in gyro_samples)

    tail = [
        (ldo_in - core_v) * abs(i_out)
        for time, ldo_in, core_v, i_out in zip(times, ldos, core, i_ldo)
        if time >= STOP - 0.002 and abs(i_out) > 0 and ldo_in > core_v
    ]
    p_settled = sum(tail) / len(tail) if tail else float("nan")
    tj_udf = AMBIENT_C + p_settled * THETA_UDFN if tail else float("nan")
    tj_sot = AMBIENT_C + p_settled * THETA_SOT if tail else float("nan")
    thermal_pass = bool(tail) and tj_udf <= TJ_LIMIT_C

    headroom = None
    if core_t is not None:
        dips = [
            ldo_in - core_v
            for time, ldo_in, core_v in zip(times, ldos, core)
            if time >= 0.007
        ]
        headroom = min(dips) if dips else None

    kind = case["kind"]
    if kind == "control":
        outcome = "control_detected" if detected and core_ok else "control_missed"
    elif kind == "bound":
        outcome = "bound_pass" if core_ok and ports_pass and gyro_ok else "bound_fail"
    elif kind == "fault":
        outcome = "pass" if core_ok and ports_pass and gyro_ok and thermal_pass else "fail"
    else:
        outcome = "pass" if core_ok and ports_pass and gyro_ok and thermal_pass else "fail"

    return {
        "core_entered": core_t is not None,
        "core_pass": bool(core_ok and core_t is not None),
        "ports_pass": bool(ports_pass),
        "gyro_pass": bool(gyro_ok),
        "thermal_pass": thermal_pass,
        "detected": bool(detected) if kind == "control" else False,
        "rx_collapsed": bool(rx_ok) if case["short"] else False,
        "core_min": core_min,
        "core_max": core_max,
        "rx_min": rx_min,
        "rx_max": rx_max,
        "gnss_min": gnss_min,
        "gnss_max": gnss_max,
        "gyro_min": gyro_min,
        "vout_min": min(vout),
        "vin_min": min(value for time, value in zip(times, vin) if time >= EVENT),
        "res_min": min(value for time, value in zip(times, res) if time >= 0.007),
        "headroom_min": headroom if headroom is not None else float("nan"),
        "p_settled": p_settled,
        "tj_udfn": tj_udf,
        "tj_sot223": tj_sot,
        "i_ldo_max": max(abs(value) for value in i_ldo),
        "i_charge_max": max(abs(value) for value in i_charge),
        "i_buck_max": max(abs(value) for value in i_buck),
        "i_bec_max": max(abs(value) for value in i_bec),
        "i_bec_settled": max(abs(value) for time, value in zip(times, i_bec) if time >= STOP - 0.002),
        "i_rx_max": max(i_rx),
        "i_gnss_max": max(i_gnss),
        "kind": kind,
        "outcome": outcome,
    }


def _jobs(step_scale: float = 1.0, only: str | None = None):
    jobs = []
    for name, case in CASES.items():
        if only and name != only and not name.startswith(only):
            continue
        jobs.append((name, case, 1e-6 * step_scale))
        if name in {pair[0] for pair in HALF_PAIRS} and (only is None or only == name):
            jobs.append((f"{name}_half", case, 0.5e-6 * step_scale))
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


def _compare_half(results: dict[str, dict]) -> list[str]:
    problems = []
    for full, half in HALF_PAIRS:
        if full not in results or half not in results:
            continue
        left, right = results[full], results[half]
        if left["outcome"] != right["outcome"]:
            problems.append(f"{full}: pass/fail changed at half step ({left['outcome']} vs {right['outcome']})")
        for key in ("core_min", "rx_min", "gnss_min"):
            delta = abs(left[key] - right[key])
            if delta > HALF_STEP_TOL_V:
                problems.append(f"{full}: {key} moved {delta * 1e3:.2f} mV at half step")
    return problems


def _write_table(results: list[dict]) -> None:
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    fieldnames = [
        "case", "step", "kind", "outcome", "core_pass", "ports_pass", "gyro_pass",
        "thermal_pass", "core_min", "rx_min", "gnss_min", "gyro_min", "res_min",
        "headroom_min", "p_settled", "tj_udfn", "tj_sot223",         "i_buck_max", "i_bec_max", "i_bec_settled",
        "i_charge_max", "i_rx_max", "i_ldo_max",
    ]
    with (EVIDENCE / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            writer.writerow(row)
    (EVIDENCE / "engine.txt").write_text(engine_version() + "\n")
    note = """# Accessory envelope notes

ESTIMATED. Behavioral ngspice envelope, not a vendor macromodel.

Copper assumption for tj_udfn: Diodes AP7361C Note 9, U-DFN3030-8 on a 2 x 2 inch FR-4 board with the minimum recommended pad and thermal vias. This is not the 46 mm flight board. tj_sot223 uses the datasheet SOT-223 reference of 110 C/W and is the rejected package. The continuous limit in this review is 125 C at 70 C ambient. Thermal shutdown in the datasheet is 150 C typical.

Forced-PWM switching ripple is not in this averaged model. The 50 mV figure in the TPS63070 datasheet is the PFM comparator ripple and is not applied here.

The slow load-step row is a 20 us loop bound. It is not the primary gate.
"""
    (EVIDENCE / "README.md").write_text(note)


def _manifest() -> None:
    paths = [
        path
        for path in EVIDENCE.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS"
    ]
    write_manifest(EVIDENCE, paths)


def run_all(only: str | None = None) -> None:
    jobs = _jobs(only=only)
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_run_one, jobs):
            results.append(result)
            print(f"{result['case']}: {result['outcome']} core_min={result['core_min']:.3f} rx_min={result['rx_min']:.3f} gnss_min={result['gnss_min']:.3f} Tj={result['tj_udfn']:.1f}")
    if only:
        return
    results.sort(key=lambda item: item["case"])
    by_name = {item["case"]: item for item in results}
    problems = _compare_half(by_name)
    missed = [item["case"] for item in results if item["outcome"] == "control_missed"]
    _write_table(results)
    (EVIDENCE / "half-step.txt").write_text(
        "\n".join(problems) + ("\n" if problems else "half-step comparisons passed\n")
    )
    _manifest()
    if problems or missed:
        for problem in problems:
            print("HALF-STEP", problem)
        for name in missed:
            print("CONTROL MISSED", name)
        raise SystemExit(1)


def verify() -> None:
    check_manifest(EVIDENCE)
    problems = []
    with (EVIDENCE / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    for row in saved:
        name = row["case"]
        case = CASES[name.removesuffix("_half")]
        header, rows = read_trace(EVIDENCE / name)
        step = float(row["step"])
        assert_valid(EVIDENCE / name, rows, STOP, step)
        fresh = metrics_for(header, rows, case)
        for key in ("outcome", "core_pass", "ports_pass", "thermal_pass"):
            if str(fresh[key]) != row[key]:
                problems.append(f"{name}: {key} {row[key]} != {fresh[key]}")
        for key in ("core_min", "rx_min", "gnss_min", "p_settled", "tj_udfn"):
            if abs(float(fresh[key]) - float(row[key])) > 1e-6:
                problems.append(f"{name}: {key} drifted")
    by_name = {}
    for row in saved:
        case = CASES[row["case"].removesuffix("_half")]
        header, rows = read_trace(EVIDENCE / row["case"])
        by_name[row["case"]] = metrics_for(header, rows, case)
    problems.extend(_compare_half(by_name))
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} accessory cases against saved traces")


if __name__ == "__main__":
    only = None
    if "--only" in sys.argv:
        only = sys.argv[sys.argv.index("--only") + 1]
    if "--verify" in sys.argv:
        verify()
    else:
        run_all(only)
