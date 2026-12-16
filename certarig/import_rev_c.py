"""Run python3 certarig/import_rev_c.py to replay three saved Rev C power cases."""

import gzip
import hashlib
import json
import math
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1] / "rev-c" / "rework"
POWER = "evidence/power/"
CASES = [
    ("rev-c-steady_nominal", "Nominal supply", "normal", "pass"),
    (
        "rev-c-regulator_defeated",
        "Unsafe control · regulator defeated",
        "fault",
        "control_detected",
    ),
    (
        "rev-c-sustained-loss",
        "Sustained supply loss",
        "loss",
        "rail_drops_on_sustained_loss",
    ),
]
# Trace vector, label, physical net, reference designators.
RAILS = [
    ("vin", "Supply input", "V5_IN", ["TP1", "F1"]),
    ("core", "Core", "VDD", ["U5", "U1"]),
    ("gyro", "IMU", "IMU_3V3", ["U2"]),
    ("prx", "Receiver", "V5_RX", ["U10", "J3"]),
    ("pgnss", "GNSS", "V5_GNSS", ["U11", "J4"]),
]
# simulation/models/electrical.py:power_result, non-shorted ports only.
BOUNDS = {
    "core": ("core_pass", 3.185, 3.415),
    "gyro": ("imu_pass", 3.15, 3.415),
    "prx": ("rx_pass", 4.80, 5.10),
    "pgnss": ("gnss_pass", 4.80, 5.10),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def parse_board(text):
    # Adapted from board-sim/scripts/repack_36.py; keep Unicode in KiCad values.
    stack = [[]]
    for token in re.findall(r'\(|\)|"(?:\\.|[^"\\])*"|[^\s()]+', text):
        if token == "(":
            stack.append([])
        elif token == ")":
            node = stack.pop()
            stack[-1].append(node)
        else:
            stack[-1].append(json.loads(token) if token.startswith('"') else token)
    require(len(stack) == 1 and stack[0][0][0] == "kicad_pcb", "Invalid PCB")
    return stack[0][0]


def children(node, key):
    return [item for item in node if isinstance(item, list) and item[0] == key]


def child(node, key):
    return children(node, key)[0]


def geometry(board, network):
    (edge,) = [
        r for r in children(board, "gr_rect") if child(r, "layer")[1] == "Edge.Cuts"
    ]
    left, top = map(float, child(edge, "start")[1:])
    right, bottom = map(float, child(edge, "end")[1:])
    parts, nets, anchors = [], {}, {}
    for fp in children(board, "footprint"):
        props = {p[1]: p[2] for p in children(fp, "property")}
        ref = props["Reference"]
        at = child(fp, "at")
        x, y = map(float, at[1:3])
        layer = child(fp, "layer")[1]
        require(ref not in anchors and left <= x <= right and top <= y <= bottom, ref)
        anchors[ref] = (x, y)
        # KiCad local y increases downward; pad angles are already board-relative.
        angle = -math.radians(float(at[3]) if len(at) > 3 else 0)
        c, s = math.cos(angle), math.sin(angle)
        nets[ref] = set()
        boxes = []
        for pad in children(fp, "pad"):
            nets[ref].update(n[1] for n in children(pad, "net"))
            pat = child(pad, "at")
            u, v = map(float, pat[1:3])
            dx, dy = c * u - s * v, s * u + c * v
            w, h = map(float, child(pad, "size")[1:])
            if len(pat) > 3:
                require(float(pat[3]) % 90 == 0, ref)
                if float(pat[3]) % 180:
                    w, h = h, w
            boxes.append((dx - w / 2, dy - h / 2, dx + w / 2, dy + h / 2))
            if (ref, pad[1]) in {("C72", "1"), ("U9", "7")}:
                saved = network["pads"][ref]
                # The auxiliary export reports C72 as front despite B.Cu pads.
                # Cross-check XY only; use the hash-verified PCB for side.
                require(
                    math.dist(saved["pos"], (x + dx, y + dy)) < 1e-6,
                    f"{ref} disagrees with KiCad pad export",
                )
        x0, y0, x1, y1 = zip(*boxes)
        parts.append(
            {
                "ref": ref,
                "value": props["Value"],
                "x": round(x - left, 6),
                "y": round(y - top, 6),
                "w": round(max(x1) - min(x0), 6),
                "h": round(max(y1) - min(y0), 6),
                "side": {"F.Cu": "front", "B.Cu": "back"}[layer],
            }
        )
    for _, _, net, refs in RAILS:
        require(all(net in nets[r] for r in refs), f"Missing connection: {net}")
    require(len(parts) == 149 and anchors["C72"] == (111, 86.5), "Unexpected placement")
    return right - left, bottom - top, sorted(parts, key=lambda p: p["ref"])


def compact(rows, start):
    # Split at the acceptance boundary so startup never masks a checked extremum.
    first = next(i for i, row in enumerate(rows) if row[0] >= start)
    keep = {0, first - 1, first, len(rows) - 1}
    for begin, end in [(0, first), (first, len(rows))]:
        for i in range(begin, end, 400):
            bucket = rows[i : min(i + 400, end)]
            keep.add(i)
            for j in range(1, len(RAILS) + 1):
                values = [r[j] for r in bucket]
                keep.update(
                    (i + values.index(min(values)), i + values.index(max(values)))
                )
    return [rows[i] for i in sorted(keep)]


def replay(spec, inputs, result, read):
    name, label, expected, outcome = spec
    case, step = inputs
    require(
        case == result["case"] and step == result["step_s"] and not case["short"], name
    )
    metrics = result["metrics"]
    deck = read(name + "/circuit.cir").decode()
    log = read(name + "/ngspice.log").decode()
    require(
        f"tran {step:.8g} 0.018 0 {step:.8g} uic" in deck
        and "ngspice-47 done" in log
        and not re.search(
            "abort|timestep too small|convergence failed|fatal", log, re.IGNORECASE
        ),
        name,
    )
    header, *lines = gzip.decompress(read(name + "/trace.txt.gz")).decode().splitlines()
    columns = header.split()
    require(
        columns
        == ["time"] + deck.split("wrdata trace.txt ")[1].splitlines()[0].split(),
        name,
    )
    indices = [columns.index(f"v({key})") for key, *_ in RAILS]
    rows = []
    for line in lines:
        row = list(map(float, line.split()))
        require(len(row) == len(columns) and all(map(math.isfinite, row)), name)
        ms = row[0] * 1000
        require(not rows or rows[-1][0] < ms, f"{name}: invalid time sequence")
        rows.append([ms, *(row[i] for i in indices)])
    require(rows[-1][0] == 18 and f"No. of Data Rows : {len(rows)}" in log, name)
    start = 7 if case["port_on"] < 0.007 else 7.9
    samples = compact(rows, start)
    checks, passed = [], {}
    for j, (key, title, _, _) in enumerate(RAILS, 1):
        for data in (rows, samples):
            values = [r[j] for r in data if start <= r[0] <= 18]
            lo, hi = min(values), max(values)
            require(
                (lo, hi)
                == (metrics[key + "_window_min"], metrics[key + "_window_max"]),
                f"{name}: {key} window mismatch",
            )
        if key in BOUNDS:
            flag, low, high = BOUNDS[key]
            passed[key] = low <= lo <= hi <= high
            require(passed[key] == metrics[flag], f"{name}: {flag}")
            checks.append(
                {
                    "label": title + " voltage",
                    "channel": key,
                    "low": low,
                    "high": high,
                    "start": start,
                    "end": 18,
                    "expected": "normal" if metrics[flag] else expected,
                }
            )
    matches = {
        "normal": all(passed.values()),
        "fault": not all(passed.values()),
        "loss": not passed["core"],
    }
    require(
        matches[expected] and metrics["outcome"] == outcome, f"{name}: wrong outcome"
    )
    print(name, outcome, len(rows), "->", len(samples), "samples")
    return {
        "id": name,
        "label": label,
        "expected": expected,
        "samples": samples,
        "checks": checks,
    }


def main():
    hashes = {}

    def source(path, expected=None):
        data = (ROOT / path).read_bytes()
        hashes[path] = hashlib.sha256(data).hexdigest()
        require(
            expected is None or hashes[path] == expected, f"SHA-256 mismatch: {path}"
        )
        return data

    manifest = {
        path: digest
        for digest, path in (
            line.split() for line in source(POWER + "SHA256SUMS").decode().splitlines()
        )
    }

    def evidence(path):
        return source(POWER + path, manifest[path])

    inputs = json.loads(evidence("inputs.json"))
    results = json.loads(evidence("results.json"))["results"]
    jobs = {name: (case, step) for name, case, step in inputs["cases"]}
    pcb = source("cad/Quad-FC-RevC.kicad_pcb", inputs["pcb_sha256"])
    source("cad/Quad-FC-RevC.kicad_sch", inputs["schematic_sha256"])
    source("evidence/geometry.json", inputs["geometry_sha256"])
    source("recheck.py", inputs["model_sha256"])
    for model in ("electrical.py", "accessory_power.py"):
        source("../simulation/models/" + model, inputs["baseline_model_sha256"][model])
    width, height, parts = geometry(
        parse_board(pcb.decode()), json.loads(source("power-network.json"))
    )
    channels = [
        {"id": k, "label": title, "unit": "V", "refs": refs}
        for k, title, _, refs in RAILS
    ]
    cases = [replay(spec, jobs[spec[0]], results[spec[0]], evidence) for spec in CASES]
    limits = (
        "Saved ngspice-47 behavioral power model, assumed loads and estimated copper. "
        "Three cases only; voltage checks exclude startup. Samples in ms preserve extrema. "
        "CAD anchors and pad spans in mm, not body outlines. No thermal, switching ripple, "
        "hardware or flight qualification."
    )
    data = {
        "id": "revc",
        "name": "Quad FC",
        "revision": "C",
        "limits": limits,
        "hashes": hashes,
        "width": width,
        "height": height,
        "parts": parts,
        "channels": channels,
        "cases": cases,
    }
    dest = HERE / "examples" / "revc.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(
        json.dumps(data, allow_nan=False, ensure_ascii=False, separators=(",", ":"))
        + "\n"
    )


if __name__ == "__main__":
    main()
