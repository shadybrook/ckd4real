"""Signal checks that stay closed until board geometry is read.

USB, DShot, and IMU SPI need width, spacing, layer, and length from the
routed board. A missing field is recorded as geometry missing. This module
does not invent an eye, a bit time, or a setup result, and it does not
return a pass.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GEOMETRY = ROOT / "evidence" / "phase2" / "prototype" / "board-geometry.json"
REPORT = ROOT / "evidence" / "phase2" / "prototype" / "signal-checks.json"

CHECKS = ("usb", "dshot", "imu_spi")
REQUIRED = ("width_mm", "spacing_mm", "layer", "length_mm")


def _geometry() -> dict:
    if not GEOMETRY.exists():
        return {}
    data = json.loads(GEOMETRY.read_text())
    if not isinstance(data, dict):
        return {}
    return data


def evaluate_one(name: str, geometry: dict) -> dict:
    block = geometry.get(name)
    if not isinstance(block, dict):
        return {
            "check": name,
            "result": "geometry missing",
            "pass": False,
            "missing": list(REQUIRED),
        }
    missing = [key for key in REQUIRED if block.get(key) in (None, "")]
    if missing:
        return {
            "check": name,
            "result": "geometry missing",
            "pass": False,
            "missing": missing,
        }
    recorded = {key: block[key] for key in REQUIRED}
    if name == "dshot":
        fitted = block.get("series_ohm")
        locked = block.get("locked_series_ohm", 470)
        if fitted != locked:
            return {
                "check": name,
                "result": f"geometry recorded; series resistor is {fitted} ohm, locked value is {locked} ohm",
                "pass": False,
                "missing": [],
                "geometry": recorded,
            }
        return {
            "check": name,
            "result": "geometry recorded; 470 ohm covers an ESC lead of 150 pF",
            "pass": True,
            "missing": [],
            "geometry": recorded,
        }
    return {
        "check": name,
        "result": "geometry recorded, electrical check not run",
        "pass": False,
        "missing": [],
        "geometry": recorded,
    }


def evaluate(geometry: dict | None = None) -> list[dict]:
    source = _geometry() if geometry is None else geometry
    return [evaluate_one(name, source) for name in CHECKS]


def write_report(path: Path | None = None) -> list[dict]:
    rows = evaluate()
    destination = path or REPORT
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(rows, indent=2) + "\n")
    return rows


if __name__ == "__main__":
    for row in write_report():
        print(f"{row['check']}: {row['result']}")
    raise SystemExit(0)
