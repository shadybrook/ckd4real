"""Frozen Rev B qualification harness.

The smoke cases exercise the accessory envelope, the half-timestep check,
and the signal checkers. The 512-draw set is generated from a frozen seed
and then refused: it runs only after a routed candidate exists, because a
redesign would retire the set.

Temperature labels are the three required corners. They select documented
electrical envelopes. This model has no separate silicon temperature node.
"""

from __future__ import annotations

import csv
import hashlib
import json
import random
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from accessory_power import (
    EVENT,
    HALF_STEP_TOL_V,
    STOP,
    metrics_for,
    netlist,
)
from signal_checks import write_report
from simharness import (
    assert_valid,
    check_manifest,
    engine_version,
    read_trace,
    run_case,
    write_manifest,
)

ROOT = Path(__file__).resolve().parents[1]
PROTO = ROOT / "evidence" / "phase2" / "prototype"
SMOKE_DIR = PROTO / "qualify-smoke"
MANIFEST_PATH = PROTO / "qualification-manifest.json"
CANDIDATE = ROOT / "cad" / "Quad-FC-RevB.kicad_pcb"

OFFICIAL_SEED = 20261209
OFFICIAL_COUNT = 512
TEMPERATURES = (-10, 25, 70)
# sha256 of the canonical 512 draw records. A generator change must fail here.
EXPECTED_DRAWS_SHA256 = "eac667aaa4e8660cf288984049d6525d7949b64c0a7b94afd29380db53e222a5"

LIMITS = {
    "core_lo_v": 3.185,
    "core_hi_v": 3.415,
    "port_lo_v": 4.80,
    "port_hi_v": 5.10,
    "gyro_lo_v": 3.15,
    "gyro_hi_v": 3.415,
    "half_step_tol_v": HALF_STEP_TOL_V,
    "tj_limit_c": 125.0,
    "dip_200_s": 200e-6,
    "dip_650_s": 650e-6,
    "event_s": EVENT,
    "stop_s": STOP,
}

ENVELOPES = {
    -10: {
        "vin": (4.90, 4.90),
        "vset": (5.00, 5.00),
        "core_v": (3.300, 3.300),
        "esr": (0.13, 0.20),
        "cout": (47e-6, 47e-6),
        "ron": (0.085, 0.110),
        "isol_r": (0.12, 0.28),
        "path": (0.14, 0.22),
        "tau": (5e-6, 5e-6),
        "load": (0.34, 0.34),
        "port": (0.20, 0.20),
    },
    25: {
        "vin": (4.90, 5.10),
        "vset": (4.95, 5.05),
        "core_v": (3.267, 3.333),
        "esr": (0.13, 0.20),
        "cout": (22.5e-6, 47e-6),
        "ron": (0.085, 0.135),
        "isol_r": (0.079, 0.28),
        "path": (0.14, 0.22),
        "tau": (5e-6, 5e-6),
        "load": (0.25, 0.34),
        "port": (0.05, 0.20),
    },
    70: {
        "vin": (4.90, 5.10),
        "vset": (4.95, 5.05),
        "core_v": (3.267, 3.300),
        "esr": (0.20, 0.27),
        "cout": (22.5e-6, 47e-6),
        "ron": (0.110, 0.135),
        "isol_r": (0.079, 0.28),
        "path": (0.14, 0.22),
        "tau": (5e-6, 5e-6),
        "load": (0.34, 0.34),
        "port": (0.20, 0.20),
    },
}


def _q(value: float) -> float:
    return float(f"{value:.8g}")


def _span(rng: random.Random, bounds: tuple[float, float]) -> float:
    low, high = bounds
    if low == high:
        return _q(low)
    return _q(low + (high - low) * rng.random())


def official_draws() -> list[dict]:
    """512 holdout draws. Deterministic. Not a license to run them yet."""
    rng = random.Random(OFFICIAL_SEED)
    rows = []
    for index in range(OFFICIAL_COUNT):
        temperature = TEMPERATURES[index % 3]
        if index % 8 == 0:
            dip = 200e-6
        elif index % 8 == 1:
            dip = 650e-6
        else:
            dip = 0.0
        row = {
            "index": index,
            "temperature_c": temperature,
            "dip": _q(dip),
            "dip_v": 4.10,
            "short": False,
            "defeat": False,
            "kind": "primary",
            "rise": 3e-4,
            "port_on": 2e-3,
        }
        for key, bounds in ENVELOPES[temperature].items():
            row[key] = _span(rng, bounds)
        rows.append(row)
    return rows


def draws_sha256(rows: list[dict]) -> str:
    payload = "\n".join(json.dumps(row, sort_keys=True) for row in rows)
    return hashlib.sha256(payload.encode()).hexdigest()


def _base(**overrides) -> dict:
    case = {
        "vin": 5.00,
        "vset": 5.00,
        "core_v": 3.300,
        "path": 0.14,
        "cout": 47e-6,
        "tau": 5e-6,
        "ron": 0.085,
        "ilim": 0.3423,
        "reservoir": 264e-6,
        "esr": 0.13,
        "isol_r": 0.28,
        "ldo_drop": 0.140,
        "rise": 3e-4,
        "dip": 0.0,
        "dip_v": 4.10,
        "port": 0.20,
        "port_on": 2e-3,
        "short": False,
        "defeat": False,
        "load": 0.34,
        "kind": "primary",
        "temperature_c": 25,
    }
    case.update(overrides)
    return case


# Named smoke cases. Expected outcomes are the harness contract.
SMOKE = (
    ("q25_nominal", _base(temperature_c=25), 1e-6, "pass"),
    (
        "qm10_cold_start",
        _base(temperature_c=-10, vin=4.90, rise=0.004, port_on=0.006),
        1e-6,
        "pass",
    ),
    (
        "q70_dip200",
        _base(
            temperature_c=70, vin=4.90, vset=4.95, core_v=3.267, path=0.22,
            cout=22.5e-6, ron=0.135, esr=0.27, isol_r=0.28, dip=200e-6,
        ),
        1e-6,
        "pass",
    ),
    (
        "q70_dip650",
        _base(
            temperature_c=70, vin=4.90, vset=4.95, core_v=3.267, path=0.22,
            cout=22.5e-6, ron=0.135, esr=0.27, isol_r=0.28, dip=650e-6,
        ),
        1e-6,
        "pass",
    ),
    (
        "q70_dip650_half",
        _base(
            temperature_c=70, vin=4.90, vset=4.95, core_v=3.267, path=0.22,
            cout=22.5e-6, ron=0.135, esr=0.27, isol_r=0.28, dip=650e-6,
        ),
        0.5e-6,
        "pass",
    ),
    (
        "q25_port_short",
        _base(temperature_c=25, short=True, kind="fault"),
        1e-6,
        "pass",
    ),
    (
        "q25_defeated",
        _base(
            temperature_c=25, vin=4.90, vset=4.95, path=0.22, dip=650e-6,
            defeat=True, kind="control",
        ),
        1e-6,
        "control_detected",
    ),
)


def manifest_document(digest: str) -> dict:
    return {
        "status": "frozen pending a routed candidate",
        "official_seed": OFFICIAL_SEED,
        "official_count": OFFICIAL_COUNT,
        "official_draws_sha256": digest,
        "temperatures_c": list(TEMPERATURES),
        "limits": LIMITS,
        "smoke": [
            {"case": name, "step_s": step, "expected": expected, "temperature_c": case["temperature_c"]}
            for name, case, step, expected in SMOKE
        ],
        "routed_candidate": CANDIDATE.relative_to(ROOT).as_posix(),
        "note": (
            "The 512 draws are generated and hashed. They are not run until "
            "cad/Quad-FC-RevB.kicad_pcb is present, because a redesign retires this set."
        ),
    }


def assert_frozen() -> str:
    rows = official_draws()
    if len(rows) != OFFICIAL_COUNT:
        raise SystemExit(f"official set has {len(rows)} rows, expected {OFFICIAL_COUNT}")
    digest = draws_sha256(rows)
    if digest != EXPECTED_DRAWS_SHA256:
        raise SystemExit(
            "Frozen draw hash does not match the generator.\n"
            f"expected {EXPECTED_DRAWS_SHA256}\n"
            f"actual   {digest}"
        )
    if MANIFEST_PATH.exists():
        saved = json.loads(MANIFEST_PATH.read_text())
        if saved.get("official_draws_sha256") != digest:
            raise SystemExit("qualification-manifest.json does not match the frozen generator")
    return digest


def _run_smoke_one(job):
    name, case, step, expected = job
    case_dir = SMOKE_DIR / name
    run_case(case_dir, netlist(case, step))
    header, rows = read_trace(case_dir)
    assert_valid(case_dir, rows, STOP, step)
    result = metrics_for(header, rows, case)
    result["case"] = name
    result["step"] = step
    result["expected"] = expected
    result["temperature_c"] = case["temperature_c"]
    (case_dir / "metrics.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def _half_problems(by_name: dict[str, dict]) -> list[str]:
    full, half = by_name.get("q70_dip650"), by_name.get("q70_dip650_half")
    if not full or not half:
        return ["half-step pair missing"]
    problems = []
    if full["outcome"] != half["outcome"]:
        problems.append(f"outcome changed ({full['outcome']} vs {half['outcome']})")
    for key in ("core_min", "rx_min", "gnss_min"):
        delta = abs(full[key] - half[key])
        if delta > HALF_STEP_TOL_V:
            problems.append(f"{key} moved {delta * 1e3:.2f} mV")
    return problems


def _write_smoke(results: list[dict]) -> None:
    SMOKE_DIR.mkdir(parents=True, exist_ok=True)
    fields = [
        "case", "temperature_c", "step", "expected", "outcome",
        "core_min", "rx_min", "gnss_min", "tj_udfn",
    ]
    with (SMOKE_DIR / "results.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in results:
            writer.writerow(row)
    by_name = {row["case"]: row for row in results}
    problems = _half_problems(by_name)
    (SMOKE_DIR / "half-step.txt").write_text(
        "\n".join(problems) + ("\n" if problems else "half-step comparison passed\n")
    )
    (SMOKE_DIR / "engine.txt").write_text(engine_version() + "\n")
    mismatches = [
        row["case"] for row in results if row["outcome"] != row["expected"]
    ]
    (SMOKE_DIR / "expectations.txt").write_text(
        "\n".join(f"{name}: outcome {by_name[name]['outcome']}" for name in mismatches) + "\n"
        if mismatches else "smoke expectations met\n"
    )
    paths = [
        path for path in SMOKE_DIR.rglob("*")
        if path.is_file() and path.name != "SHA256SUMS"
    ]
    write_manifest(SMOKE_DIR, paths)
    if problems or mismatches:
        for problem in problems:
            print("HALF-STEP", problem)
        for name in mismatches:
            print("EXPECTED", name, by_name[name]["expected"], "got", by_name[name]["outcome"])
        raise SystemExit(1)


def smoke() -> None:
    digest = assert_frozen()
    PROTO.mkdir(parents=True, exist_ok=True)
    MANIFEST_PATH.write_text(json.dumps(manifest_document(digest), indent=2) + "\n")
    signals = write_report()
    for row in signals:
        print(f"signal {row['check']}: {row['result']}")
        if row["pass"]:
            raise SystemExit("a signal check returned a pass without an electrical model")
        if row["result"] == "geometry missing" and row["missing"] != list(("width_mm", "spacing_mm", "layer", "length_mm")):
            raise SystemExit(f"unexpected missing fields for {row['check']}")
    results = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(_run_smoke_one, SMOKE):
            results.append(result)
            print(
                f"{result['case']}: {result['outcome']} "
                f"T={result['temperature_c']} core={result['core_min']:.3f} "
                f"rx={result['rx_min']:.3f}"
            )
    results.sort(key=lambda item: item["case"])
    _write_smoke(results)


def verify() -> None:
    assert_frozen()
    check_manifest(SMOKE_DIR)
    with (SMOKE_DIR / "results.csv").open() as handle:
        saved = list(csv.DictReader(handle))
    expected = {name: outcome for name, _case, _step, outcome in SMOKE}
    problems = []
    by_name = {}
    for row in saved:
        name = row["case"]
        case = next(item[1] for item in SMOKE if item[0] == name)
        header, traces = read_trace(SMOKE_DIR / name)
        assert_valid(SMOKE_DIR / name, traces, STOP, float(row["step"]))
        fresh = metrics_for(header, traces, case)
        by_name[name] = fresh
        by_name[name]["outcome"] = fresh["outcome"]
        if fresh["outcome"] != row["outcome"]:
            problems.append(f"{name}: outcome drifted")
        if fresh["outcome"] != expected[name]:
            problems.append(f"{name}: expected {expected[name]}, got {fresh['outcome']}")
        for key in ("core_min", "rx_min", "gnss_min"):
            if abs(fresh[key] - float(row[key])) > 1e-6:
                problems.append(f"{name}: {key} drifted")
    problems.extend(_half_problems(by_name))
    report = json.loads((PROTO / "signal-checks.json").read_text())
    if [row["result"] for row in report] != ["geometry missing"] * 3:
        problems.append("signal report is not three geometry-missing rows")
    if any(row["pass"] for row in report):
        problems.append("a signal check passed")
    if problems:
        print("\n".join(problems))
        raise SystemExit(1)
    print(f"verified {len(saved)} smoke cases and the frozen {OFFICIAL_COUNT}-draw hash")


def official() -> None:
    assert_frozen()
    if not CANDIDATE.exists():
        print(
            "Official 512-draw qualification is refused. "
            f"No routed candidate at {CANDIDATE}. "
            "A redesign would retire this frozen set. "
            "Add the routed Rev B board and re-plan before running the draws."
        )
        raise SystemExit(2)
    print(
        "Official 512-draw qualification is refused. "
        f"{CANDIDATE} is present, and this frozen set still waits for a layout re-plan. "
        "A redesign retires the set instead of running it against a changed board."
    )
    raise SystemExit(2)


if __name__ == "__main__":
    if "--official" in sys.argv:
        official()
    elif "--verify" in sys.argv:
        verify()
    elif "--smoke" in sys.argv:
        smoke()
    else:
        print("Use --smoke, --verify, or --official.")
        raise SystemExit(2)
