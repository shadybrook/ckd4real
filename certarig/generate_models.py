"""Regenerate trusted examples with .venv/bin/python -B generate_models.py (ngspice 47)."""

import hashlib
import itertools
import json
import math
import re
import runpy
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from domain import Board, Channel, evaluate
from import_rev_c import CASES, HERE, POWER, ROOT, child, children, parse_board, require

SOURCE = HERE.parent / ".claude/worktrees/flight-computer-design-review-bc1351"
COMMIT = "3bc8affe29831b7d372150dbefb1c6b564e45809"
MODELS = HERE / "models"
EXAMPLES = HERE / "examples"

# Logical series stages, not copper routes. Shunt clamps are channel anchors,
# not series stages. U9 includes its switching loop on the accessory branch.
CORE = ["TP1", "F1", "Q1", "U7", "U6", "U5"]
ACCESSORY = ["TP1", "F1", "Q1", "U9"]
PATHS = {
    "board-b": {
        "bat": ["CELL", "BAT"],
        "res": ["CELL", "BAT", "SW", "DIO", "RES"],
        "vdd": ["CELL", "BAT", "SW", "DIO", "RES", "BB", "FC"],
    },
    "board-c": {
        "vin": ["J2", "U4"],
        "v5": ["J2", "U4", "L1"],
        "ldo_o": ["J2", "U4", "L1", "D2", "U5", "U1"],
    },
    "revc": {
        "vin": ["TP1", "F1"],
        "core": CORE + ["U1"],
        "gyro": CORE + ["R13", "U2"],
        "prx": ACCESSORY + ["U10", "J3"],
        "pgnss": ACCESSORY + ["U11", "J4"],
    },
}


ROLES = {
    "board-b": {
        "CELL": (
            "series",
            "Open-circuit cell. Motor current is drawn from the loaded side of this model.",
        ),
        "BAT": (
            "measured",
            "Loaded cell node after the modeled internal resistance and motor current.",
        ),
        "SW": (
            "series",
            "Battery connector. The bounce case opens this connection for 1 ms.",
        ),
        "DIO": (
            "series",
            "Ideal-diode stage in the LM66100 class. It conducts only toward the reservoir.",
        ),
        "RES": (
            "measured",
            "Reservoir capacitor that supplies the regulator while the connector is open.",
        ),
        "BB": (
            "series",
            "Behavioral buck-boost in the TPS63802 class, not the manufacturer circuit.",
        ),
        "FC": (
            "measured",
            "Flight-computer load. The core voltage is solved at this block.",
        ),
    },
    "board-c": {
        "J2": ("series", "Power connector. The modeled battery enters the board here."),
        "D1": (
            "shunt",
            "Protection diode to ground. It belongs to the buck input, and the logical path does not pass through it.",
        ),
        "U4": (
            "measured",
            "Buck regulator. The input voltage is solved at this device using a behavioral model.",
        ),
        "L1": (
            "series",
            "Buck inductor in the logical path from the regulator to the 5 V output.",
        ),
        "D2": (
            "series",
            "Diode included in the core path. This behavioral model omits its forward drop.",
        ),
        "U5": (
            "series",
            "Behavioral 3.3 V regulator stage, not the manufacturer circuit.",
        ),
        "U1": (
            "measured",
            "Flight-computer core. The 3.3 V result is solved at this device.",
        ),
    },
    "revc": {
        "TP1": ("series", "Development supply input for the saved Rev C power model."),
        "F1": ("series", "Input fuse in the logical path."),
        "Q1": ("series", "Ideal-diode stage feeding the reservoir."),
        "U7": ("series", "Behavioral buck stage."),
        "U6": ("series", "Reservoir and regulator-input stage."),
        "U5": ("series", "Behavioral 3.3 V regulator."),
        "U1": ("measured", "Processor core, where the core voltage is solved."),
        "R13": ("series", "Series resistor between the core rail and the IMU."),
        "U2": ("measured", "IMU, where its supply voltage is solved."),
        "U9": ("series", "Behavioral 5 V stage feeding the accessory switches."),
        "U10": ("series", "Receiver load switch in the logical path."),
        "J3": ("measured", "Receiver connector, where the receiver voltage is solved."),
        "U11": ("series", "GNSS load switch in the logical path."),
        "J4": ("measured", "GNSS connector, where the GNSS voltage is solved."),
    },
}

STORIES = {
    "board-b": {
        "hover": {
            "condition": "Open-circuit cell voltage 3.80 V. Motor current reaches 4 A at 1 ms, and the flight-computer load increases at 5.01 ms.",
            "question": "Does the modeled core stay between its hover floor and 3.6 V?",
            "boundary": "The 3.6 V ceiling and 1.8–4.35 V input screens are illustrative. This is a functional diagram, not a PCB, and these are not cell measurements.",
            "events": [
                {"time": 1, "label": "Motors at hover"},
                {"time": 5.01, "label": "Flight-computer load"},
            ],
        },
        "punch": {
            "condition": "Open-circuit cell voltage 3.30 V. Motor current rises from 4 A to 12 A at 11 ms.",
            "question": "Does the modeled core stay at or above its punch floor while the motors draw 12 A?",
            "boundary": "The floors come from the 1S model sweep. A pass does not qualify a manufactured flight computer or its battery.",
            "events": [
                {"time": 5.01, "label": "Flight-computer load"},
                {"time": 11, "label": "Punch current"},
            ],
        },
        "bounce": {
            "condition": "Open-circuit cell voltage 3.30 V. The connector opens for 1 ms at 20.01 ms.",
            "question": "Does the core fall below its ride-through floor while the connector is open?",
            "boundary": "This check expects a fault. A pass means the voltage drop was detected. It does not mean a physical board survives the bounce.",
            "events": [
                {"time": 20.01, "label": "Connector opens"},
                {"time": 21.01, "label": "Connector closes"},
            ],
        },
    },
    "board-c": {
        "4S_full-spike0": {
            "condition": "A full 4-cell pack is modeled at 16.8 V. At 10.01 ms the 5 V load changes from 0.5 A to 2 A.",
            "question": "After 2 ms, does the behavioral 5 V output stay between 4.75 and 5.25 V and the core stay within 3.3 V ±3%?",
            "boundary": "A buck-input pass only means every solved sample stayed between 0 and 38 V. It rejects an excessive input; it does not show regulation, copper loss, or a physical measurement. The source event labeled sag raises this model’s bus from 5 to 9 ms.",
            "events": [
                {"time": 5, "label": "Modeled bus rise"},
                {"time": 10.01, "label": "Load changes"},
            ],
        },
        "2S_empty-spike0": {
            "condition": "A depleted 2-cell pack is modeled at 6.0 V, with the same load change at 10.01 ms.",
            "question": "Can the behavioral regulator hold the 5 V and core windows from this low input?",
            "boundary": "The buck-input window remains 0–38 V, so its pass does not prove that the pack supports the load. The 5 V and core windows carry that question.",
            "events": [
                {"time": 5, "label": "Modeled bus rise"},
                {"time": 10.01, "label": "Load changes"},
            ],
        },
        "6S_full-spike35": {
            "condition": "A full 6-cell pack is modeled at 25.2 V. The load changes at 10.01 ms, and a 35 V surge is applied at 15.001 ms for about 0.02 ms.",
            "question": "Does the solved input stay at or below 38 V during the surge while the 5 V and core rails stay inside their windows?",
            "boundary": "38 V is this model’s screen, not a component rating. The surge uses a separate 0.5 ohm source rather than the normal wiring resistance.",
            "events": [
                {"time": 10.01, "label": "Load changes"},
                {"time": 15.001, "label": "35 V surge"},
            ],
        },
    },
    "revc": {
        "rev-c-steady_nominal": {
            "condition": "The development supply reaches 5 V at 0.3 ms. Accessory loads start at 2 ms, and the core load increases at 6 ms.",
            "question": "From 7 to 18 ms, do the core, IMU, receiver, and GNSS rails stay inside their windows?",
            "boundary": "The solver uses a behavioral regulator and an estimated copper resistance. A pass is not a switching, thermal, or physical qualification.",
            "events": [
                {"time": 0.3, "label": "Supply reaches 5 V"},
                {"time": 6, "label": "Core load increases"},
            ],
        },
        "rev-c-regulator_defeated": {
            "condition": "The regulator input is held at 4.1 V from 8.005 ms to 8.65 ms.",
            "question": "Do the receiver and GNSS rails leave their windows while the core and IMU stay inside theirs?",
            "boundary": "A pass on a receiver or GNSS check means that fault was detected. A pass on the core means that rail stayed inside its window. Neither qualifies the physical regulator.",
            "events": [
                {"time": 8.005, "label": "Regulator defeated"},
                {"time": 8.655, "label": "Input restored"},
            ],
        },
        "rev-c-sustained-loss": {
            "condition": "The supply falls to 0 V from 8.005 ms until 16 ms.",
            "question": "Do the checked rails fall below their lower limits during the outage?",
            "boundary": "A pass means the expected loss was detected in the saved model. It does not measure hold-up on a built board.",
            "events": [
                {"time": 8.005, "label": "Supply lost"},
                {"time": 16.005, "label": "Supply restored"},
            ],
        },
    },
}


def explain(board):
    data = board.model_dump()
    roles, stories = ROLES[board.id], STORIES[board.id]
    require(set(stories) == {case["id"] for case in data["cases"]}, board.id)
    for part in data["parts"]:
        if part["ref"] in roles:
            part["role"], part["note"] = roles[part["ref"]]
    for case in data["cases"]:
        case.update(stories[case["id"]])
    explained = Board.model_validate(data)
    require(
        all(part.ref in {p.ref for p in explained.parts} for part in explained.parts),
        board.id,
    )
    return explained


def write_paths():
    payload = {
        **PATHS,
        "roles": {
            board: {
                ref: {"role": role, "note": note} for ref, (role, note) in parts.items()
            }
            for board, parts in ROLES.items()
        },
    }
    (MODELS / "paths.json").write_text(json.dumps(payload, indent=2) + "\n")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def source(path, hashes):
    data = subprocess.check_output(["git", "-C", SOURCE, "show", f"{COMMIT}:{path}"])
    hashes[path] = digest(data)
    return data


def model(name, hashes):
    # Import only pinned source, in scratch space. Never invoke the sweep
    # entry points (they overwrite the source project's evidence).
    with TemporaryDirectory() as tmp:
        for filename in ("simharness.py", name):
            (Path(tmp) / filename).write_bytes(source("model/" + filename, hashes))
        old_path = sys.path.copy()
        try:
            return runpy.run_path(str(Path(tmp) / name))
        finally:
            sys.path[:] = old_path


def placements(pcb):
    # QFC-C uses four Edge.Cuts segments rather than Rev C's gr_rect.
    edges = [e for e in children(pcb, "gr_line") if child(e, "layer")[1] == "Edge.Cuts"]
    xs, ys = zip(*(map(float, child(e, "start")[1:]) for e in edges))
    require(len(edges) == 4 and set(xs) == set(ys) == {100, 136}, "QFC-C outline")
    parts = []
    for fp in children(pcb, "footprint"):
        props = {p[1]: p[2] for p in children(fp, "property")}
        at = child(fp, "at")
        x, y = map(float, at[1:3])
        a = -math.radians(float(at[3]) if len(at) > 3 else 0)
        c, s = math.cos(a), math.sin(a)
        boxes = []
        for pad in children(fp, "pad"):
            pos = child(pad, "at")
            u, v = map(float, pos[1:3])
            dx, dy = c * u - s * v, s * u + c * v
            w, h = map(float, child(pad, "size")[1:])
            angle = float(pos[3]) if len(pos) > 3 else 0
            require(angle % 90 == 0, props["Reference"])
            if angle % 180:
                w, h = h, w
            boxes.append((dx - w / 2, dy - h / 2, dx + w / 2, dy + h / 2))
        x0, y0, x1, y1 = zip(*boxes)
        parts.append(
            {
                "ref": props["Reference"],
                "value": props["Value"],
                "x": round(x - min(xs), 6),
                "y": round(y - min(ys), 6),
                "w": round(max(x1) - min(x0), 6),
                "h": round(max(y1) - min(y0), 6),
                "side": {"F.Cu": "front", "B.Cu": "back"}[child(fp, "layer")[1]],
            }
        )
    require(len(parts) == 95, "QFC-C placements")
    return sorted(parts, key=lambda p: p["ref"])


def verify_paths(board, pcb):
    paths = PATHS[board.id]
    require(set(paths) == {c.id for c in board.channels}, board.id)
    refs = {p.ref for p in board.parts}
    for path in paths.values():
        require(set(path) <= refs, path)
    if pcb is None:
        return
    nets = {}
    for fp in children(pcb, "footprint"):
        ref = next(p[2] for p in children(fp, "property") if p[1] == "Reference")
        nets[ref] = {n[1] for p in children(fp, "pad") for n in children(p, "net")}
    power = {
        "V5_IN",
        "V5_FUSED",
        "V5_AUX",
        "V5_LIM",
        "V5_CORE",
        "VDD",
        "IMU_3V3",
        "V5_ACC",
        "V5_RX",
        "V5_GNSS",
        "VBAT",
        "BUCK_SW",
        "V5",
        "LDO_IN",
    }
    for path in paths.values():
        for a, b in itertools.pairwise(path):
            require(nets[a] & nets[b] & power, f"{a} -> {b}")


def solve(deck, channels, end):
    vectors = re.findall(r"^wrdata trace.txt (.+)$", deck, re.MULTILINE)
    require(
        len(vectors) == len(re.findall(r"^tran ", deck, re.MULTILINE)) == 1,
        "deck format",
    )
    with TemporaryDirectory() as tmp:
        (Path(tmp) / "case.cir").write_text(deck)
        run = subprocess.run(
            ["ngspice", "-n", "-b", "case.cir"],
            cwd=tmp,
            timeout=30,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=True,
        )
        require(
            "ngspice-47 done" in run.stdout
            and not re.search(
                r"abort|timestep too small|convergence failed|fatal|singular matrix|error:",
                run.stdout,
                re.IGNORECASE,
            ),
            run.stdout[-1000:],
        )
        with (Path(tmp) / "trace.txt").open() as trace:
            header = next(trace).split()
            require(header == ["time", *vectors[0].split()], header)
            indices = [header.index(f"v({ch.id})") for ch in channels]
            rows = []
            for line in trace:
                values = list(map(float, line.split()))
                require(
                    len(values) == len(header) and all(map(math.isfinite, values)), line
                )
                ms = values[0] * 1000
                require(not rows or rows[-1][0] < ms, "invalid time sequence")
                rows.append([ms, *(values[i] for i in indices)])
    require(
        rows[-1][0] == end and f"No. of Data Rows : {len(rows)}" in run.stdout,
        "partial trace",
    )
    return rows


def compact(rows, first):
    # Preserve extrema separately on either side of the acceptance boundary.
    keep = {0, first - 1, first, len(rows) - 1}
    for start, stop in ((0, first), (first, len(rows))):
        for i in range(start, stop, 400):
            bucket = range(i, min(stop, i + 400))
            keep.add(i)
            for j in range(1, len(rows[0])):
                keep.add(min(bucket, key=lambda k: rows[k][j]))
                keep.add(max(bucket, key=lambda k: rows[k][j]))
    return [rows[i] for i in sorted(keep)]


def channel(key, label, *refs):
    return {"id": key, "label": label, "unit": "V", "refs": list(refs)}


def board_b():
    hashes = {}
    m = model("one_s_power.py", hashes)
    source("hw/board-b/SPEC.md", hashes)
    blocks = [
        ("CELL", "1S cell", 5, 5),
        ("BAT", "Loaded bus", 15, 5),
        ("SW", "Connector", 25, 5),
        ("DIO", "LM66100", 35, 5),
        ("RES", "100 µF effective", 35, 15),
        ("BB", "TPS63802 class", 25, 15),
        ("FC", "250–300 mA load", 15, 15),
    ]
    parts = [
        {
            "ref": r,
            "value": "Functional block: " + v,
            "x": x,
            "y": y,
            "w": 8,
            "h": 5,
            "side": "front",
        }
        for r, v, x, y in blocks
    ]
    channels = [
        channel("vdd", "Core", "BB", "FC"),
        channel("res", "Reservoir", "RES"),
        channel("bat", "Loaded cell", "BAT"),
    ]
    specs = []
    for ocv, load, label, floor in [
        (3.8, "hover", "Hover · 3.80 V", m["HOVER_MIN"]),
        (3.3, "punch", "Punch · 3.30 V", m["PUNCH_MIN"]),
        (3.3, "bounce", "Connector bounce · 1 ms", m["BOUNCE_MIN"]),
    ]:
        fault = "fault" if load == "bounce" else "normal"
        specs.append(
            (
                load,
                label,
                fault,
                m["netlist"](ocv, load, 100, "buckboost"),
                [(floor, 3.6, fault), (1.8, 4.35, fault), (1.8, 4.35, fault)],
            )
        )
    limits = (
        "Functional block diagram only, arbitrary units; no Board B CAD. Selected 1S "
        "buck-boost model, proposed 100 µF effective reservoir. Core floors from sweep; "
        "3.6 V ceiling and 1.8–4.35 V input screens are illustrative (UVLO midpoint "
        "and maximum cell OCV). Bounce is a known ride-through failure. The loaded "
        "bus spike at switch opening is model-dependent, not a measured cell voltage."
    )
    return build(
        "board-b",
        "Board B · 1S functional diagram",
        "B",
        limits,
        hashes,
        40,
        20,
        parts,
        channels,
        specs,
        m["STOP"],
        None,
    )


def board_c():
    hashes = {}
    m = model("bec_6s.py", hashes)
    pcb = parse_board(source("hw/board-c/cad/QFC-C.kicad_pcb", hashes).decode())
    channels = [
        channel("vin", "Buck input", "J2", "D1", "U4"),
        channel("v5", "Buck output", "L1", "D2"),
        channel("ldo_o", "Core", "U5", "U1"),
    ]
    bounds = [
        (0, m["VIN_ABS"], "normal"),
        (m["V5_LO"], m["V5_HI"], "normal"),
        (m["VDD_LO"], m["VDD_HI"], "normal"),
    ]
    specs = []
    for pack, spike, label in [
        ("4S_full", 0, "4S full · load step"),
        ("2S_empty", 0, "2S empty · low input"),
        ("6S_full", 35, "6S full · 35 V surge"),
    ]:
        deck = m["netlist"](*m["PACKS"][pack], spike)
        specs.append((f"{pack}-spike{spike}", label, "normal", deck, bounds))
    limits = (
        "QFC-C CAD anchors and pad spans in mm, not body outlines. ESC-fed path only. "
        "Source model omits D2 drop, USB and realistic LDO input current (Vsns3 "
        "feeds a 1 GΩ tie); behavioral stages are not U4/U5 vendor models. "
        "38 V is the sweep ceiling, not a rating claim. Source Bsag polarity raises "
        "the bus during punch; surge uses a separate 0.5 Ω source. No failing source case."
    )
    return build(
        "board-c",
        "Board C · 2–6S",
        "C",
        limits,
        hashes,
        36,
        36,
        placements(pcb),
        channels,
        specs,
        m["STOP"],
        pcb,
    )


def build(
    key,
    name,
    revision,
    limits,
    hashes,
    width,
    height,
    parts,
    channels,
    specs,
    stop,
    pcb,
):
    cases, traces, decks = [], {}, {}
    end = stop * 1000
    for case, label, expected, deck, bounds in specs:
        filename = case + ".cir"
        decks[filename] = deck.encode()
        hashes[filename] = digest(decks[filename])
        rows = solve(deck, [Channel.model_validate(ch) for ch in channels], end)
        traces[case] = rows
        first = next(i for i, r in enumerate(rows) if r[0] > 2)
        checks = [
            {
                "channel": ch["id"],
                "label": ch["label"] + " voltage",
                "low": low,
                "high": high,
                "start": rows[first][0],
                "end": end,
                "expected": exp,
            }
            for ch, (low, high, exp) in zip(channels, bounds, strict=True)
        ]
        cases.append(
            {
                "id": case,
                "label": label,
                "expected": expected,
                "samples": compact(rows, first),
                "checks": checks,
            }
        )
    limits += (
        f" Source {COMMIT}; ngspice-47 behavioral subset, assumed loads. "
        "Checks after 2 ms; compact previews preserve checked extrema. "
        "Logical paths, not copper. No hardware qualification."
    )
    board = Board.model_validate(
        {
            "id": key,
            "name": name,
            "revision": revision,
            "limits": limits,
            "hashes": hashes,
            "width": width,
            "height": height,
            "parts": parts,
            "channels": channels,
            "cases": cases,
        }
    )
    board = explain(board)
    verify_paths(board, pcb)
    verify_cases(board, traces)
    return board, decks


def verify_cases(board, traces):
    for case in board.cases:
        rows = traces[case.id]
        for check in case.checks:
            full = evaluate(board, case, check, case.expected, rows)
            preview = evaluate(board, case, check, case.expected, case.samples)
            require(full["passed"] and full == preview, (case.id, full, preview))
        print(board.id, case.id, len(rows), "->", len(case.samples), case.expected)


def rev_c():
    board = Board.model_validate_json((EXAMPLES / "revc.json").read_bytes())
    pcb = (ROOT / "cad/Quad-FC-RevC.kicad_pcb").read_bytes()
    require(digest(pcb) == board.hashes["cad/Quad-FC-RevC.kicad_pcb"], "Rev C PCB")
    verify_paths(board, parse_board(pcb.decode()))
    decks, traces = {}, {}
    for name, *_ in CASES:
        path = POWER + name + "/circuit.cir"
        data = (ROOT / path).read_bytes()
        require(digest(data) == board.hashes[path], path)
        decks[name + ".cir"] = data
        traces[name] = solve(data.decode(), board.channels, 18)
    board = explain(board)
    verify_cases(board, traces)
    return board, decks


if __name__ == "__main__":
    for board, decks in (board_b(), board_c(), rev_c()):
        directory = MODELS / board.id
        directory.mkdir(parents=True, exist_ok=True)
        for filename, data in decks.items():
            (directory / filename).write_bytes(data)
        (EXAMPLES / (board.id + ".json")).write_text(board.model_dump_json() + "\n")
    write_paths()
