"""Screen the Rev C courtyards against a 25.5 mm whoop mount.

This reads the Rev C board only. It does not move a part and it does not
open the 36 mm copy. A pass would be a square outline that holds the
processor and the four large connectors inside the copper-to-edge rule
and clear of the mounting holes. It would still not be a routed board.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

REV_C = Path("/Users/chintandedhia/100xDevs/flight-computer/rev-c/rework/cad/Quad-FC-RevC.kicad_pcb")
OUT = Path(__file__).resolve().parent / "whoop-screen.json"
EDGE = 0.5
GAP = 0.25
HOLE_R = 2.0
MOUNT = 25.5
WHOOP_MAX = 32.0
REFS = ("U1", "J1", "J2", "J3", "J4")


def tokenize(data: str) -> list[str]:
    return re.findall(r'\(|\)|"(?:\\.|[^"])*"|[^\s()]+', data)


def parse(data: str):
    tokens = tokenize(data)

    def read(i: int):
        tok = tokens[i]
        if tok == "(":
            i += 1
            node = []
            while tokens[i] != ")":
                child, i = read(i)
                node.append(child)
            return node, i + 1
        if tok.startswith('"'):
            return bytes(tok[1:-1], "utf-8").decode("unicode_escape"), i + 1
        return tok, i + 1

    tree, _ = read(0)
    return tree


def child(node, name):
    for item in node:
        if isinstance(item, list) and item and item[0] == name:
            return item
    return None


def prop(node, key):
    for item in node:
        if isinstance(item, list) and item and item[0] == "property" and len(item) > 2 and item[1] == key:
            return item[2]
    return None


def courtyard(fp):
    xs, ys = [], []
    for item in fp:
        if not (isinstance(item, list) and item and item[0] in {"fp_rect", "fp_line", "fp_circle"}):
            continue
        lay = child(item, "layer")
        if not lay or "CrtYd" not in str(lay[1]):
            continue
        if item[0] in {"fp_rect", "fp_line"}:
            start, end = child(item, "start"), child(item, "end")
            pts = [(float(start[1]), float(start[2])), (float(end[1]), float(end[2]))]
        else:
            center, end = child(item, "center"), child(item, "end")
            cx, cy = float(center[1]), float(center[2])
            radius = math.hypot(float(end[1]) - cx, float(end[2]) - cy)
            pts = [(cx - radius, cy - radius), (cx + radius, cy + radius)]
        for x, y in pts:
            xs.append(x)
            ys.append(y)
    return min(xs), min(ys), max(xs), max(ys)


def sizes():
    tree = parse(REV_C.read_text())
    found = {}
    for fp in tree:
        if not (isinstance(fp, list) and fp and fp[0] == "footprint"):
            continue
        ref = prop(fp, "Reference")
        if ref not in REFS:
            continue
        box = courtyard(fp)
        width, height = box[2] - box[0], box[3] - box[1]
        found[ref] = {
            "width_mm": round(width, 3),
            "height_mm": round(height, 3),
            "depth_mm": round(min(width, height), 3),
            "length_mm": round(max(width, height), 3),
        }
    missing = [ref for ref in REFS if ref not in found]
    if missing:
        raise SystemExit(f"missing courtyards: {missing}")
    return found


def holes(side: float):
    center = side / 2
    half = MOUNT / 2
    return (
        (center - half, center - half),
        (center + half, center - half),
        (center - half, center + half),
        (center + half, center + half),
    )


def hits_hole(box, points) -> bool:
    for hx, hy in points:
        x = min(max(hx, box[0]), box[2])
        y = min(max(hy, box[1]), box[3])
        if (x - hx) ** 2 + (y - hy) ** 2 < HOLE_R ** 2:
            return True
    return False


def inside(box, side: float) -> bool:
    return box[0] >= EDGE and box[1] >= EDGE and box[2] <= side - EDGE and box[3] <= side - EDGE


def overlap(a, b) -> bool:
    return not (a[2] + GAP <= b[0] or b[2] + GAP <= a[0] or a[3] + GAP <= b[1] or b[3] + GAP <= a[1])


def place(side: float, parts: dict) -> dict | None:
    """Put the processor in the middle and one connector on each edge."""
    points = holes(side)
    mcu_w = parts["U1"]["width_mm"]
    mcu_h = parts["U1"]["height_mm"]
    order = (
        ("J1", "E"),
        ("J4", "W"),
        ("J2", "S"),
        ("J3", "N"),
    )
    # Shift the processor in 0.5 mm steps. The USB side needs the deeper bay.
    for dx in [i * 0.5 for i in range(-8, 9)]:
        for dy in [i * 0.5 for i in range(-8, 9)]:
            cx = side / 2 + dx
            cy = side / 2 + dy
            mcu = (cx - mcu_w / 2, cy - mcu_h / 2, cx + mcu_w / 2, cy + mcu_h / 2)
            if not inside(mcu, side) or hits_hole(mcu, points):
                continue
            placed = {"U1": mcu}
            ok = True
            for ref, edge in order:
                depth = parts[ref]["depth_mm"]
                length = parts[ref]["length_mm"]
                if edge == "E":
                    box = (side - EDGE - depth, cy - length / 2, side - EDGE, cy + length / 2)
                elif edge == "W":
                    box = (EDGE, cy - length / 2, EDGE + depth, cy + length / 2)
                elif edge == "S":
                    box = (cx - length / 2, EDGE, cx + length / 2, EDGE + depth)
                else:
                    box = (cx - length / 2, side - EDGE - depth, cx + length / 2, side - EDGE)
                if not inside(box, side) or hits_hole(box, points):
                    ok = False
                    break
                if any(overlap(box, other) for other in placed.values()):
                    ok = False
                    break
                placed[ref] = box
            if ok:
                return {ref: [round(v, 3) for v in box] for ref, box in placed.items()}
    return None


def main() -> None:
    parts = sizes()
    rows = []
    first = None
    for side_tenth in range(250, 461, 5):
        side = side_tenth / 10
        boxes = place(side, parts)
        row = {
            "outline_mm": side,
            "whoop_class": side <= WHOOP_MAX,
            "fits_five": boxes is not None,
        }
        if boxes and first is None:
            first = {"outline_mm": side, "boxes": boxes}
            row["boxes"] = boxes
        rows.append(row)
    whoop_hits = [row["outline_mm"] for row in rows if row["whoop_class"] and row["fits_five"]]
    report = {
        "source": str(REV_C),
        "parts_mm": parts,
        "mount_mm": MOUNT,
        "hole_keepout_radius_mm": HOLE_R,
        "copper_edge_mm": EDGE,
        "whoop_outline_limit_mm": WHOOP_MAX,
        "whoop_limit_note": "ASSUMED. 32 mm is the largest square treated as a whoop-class outline in this screen. It is not a measured bay.",
        "fits_inside_whoop_limit": bool(whoop_hits),
        "smallest_square_mm": None if first is None else first["outline_mm"],
        "smallest_boxes": None if first is None else first["boxes"],
        "samples": [row for row in rows if row["outline_mm"] in {28, 30, 32, 36, 46} or row.get("boxes")],
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(
        f"smallest {report['smallest_square_mm']} mm; "
        f"fits at or under {WHOOP_MAX} mm: {report['fits_inside_whoop_limit']}"
    )


if __name__ == "__main__":
    main()
