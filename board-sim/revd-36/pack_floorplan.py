"""Place the copied Rev C circuit inside a 36 mm outline.

The schematic is not edited. Copper is not poured here. This file only
chooses positions. A later pcbnew step writes them onto the copy.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

PCB = Path(__file__).resolve().parent / "cad" / "Quad-FC-RevC.kicad_pcb"
OUT = Path(__file__).resolve().parent / "evidence" / "floorplan-1.json"

BOARD = 36.0
EDGE = 0.55
GAP = 0.30
HOLE_R = 3.05
POWER = {
    "GND",
    "VDD",
    "+3V3",
    "3V3",
    "V3V3",
    "V5_IN",
    "V5_ACC",
    "V5_CORE",
    "V5_FUSED",
    "V5_AUX",
    "V5_LIM",
    "VBAT",
    "LED",
}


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

    tree, end = read(0)
    if end != len(tokens):
        raise SystemExit(f"parser stopped at {end} of {len(tokens)}")
    return tree


def children(node, name):
    return [item for item in node if isinstance(item, list) and item and item[0] == name]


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


def num(value) -> float:
    return float(value)


def local_courtyard(fp) -> tuple[float, float, float, float] | None:
    xs, ys = [], []
    for item in fp:
        if not (isinstance(item, list) and item and item[0] in {"fp_rect", "fp_line", "fp_poly", "fp_circle"}):
            continue
        lay = child(item, "layer")
        if not lay or "CrtYd" not in str(lay[1]):
            continue
        pts = []
        if item[0] in {"fp_rect", "fp_line"}:
            start, end = child(item, "start"), child(item, "end")
            pts = [(num(start[1]), num(start[2])), (num(end[1]), num(end[2]))]
        elif item[0] == "fp_circle":
            center, end = child(item, "center"), child(item, "end")
            if center is None:
                center = child(item, "center")
            cx, cy = num(center[1]), num(center[2])
            radius = math.hypot(num(end[1]) - cx, num(end[2]) - cy)
            pts = [(cx - radius, cy - radius), (cx + radius, cy + radius)]
        else:
            for sub in item:
                if isinstance(sub, list) and sub and sub[0] == "pts":
                    for pt in sub[1:]:
                        if isinstance(pt, list) and pt and pt[0] == "xy":
                            pts.append((num(pt[1]), num(pt[2])))
        for x, y in pts:
            xs.append(x)
            ys.append(y)
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


def pad_box(fp) -> tuple[float, float, float, float]:
    xs, ys = [], []
    for pad in children(fp, "pad"):
        at = child(pad, "at")
        size = child(pad, "size")
        if at is None or size is None:
            continue
        x, y = num(at[1]), num(at[2])
        w, h = num(size[1]), num(size[2])
        xs.extend((x - w / 2, x + w / 2))
        ys.extend((y - h / 2, y + h / 2))
    if not xs:
        return (-1, -1, 1, 1)
    return min(xs), min(ys), max(xs), max(ys)


def has_through_hole(fp) -> bool:
    for pad in children(fp, "pad"):
        if len(pad) > 2 and pad[2] in {"thru_hole", "np_thru_hole"}:
            return True
    return False


def pad_nets(fp) -> set[str]:
    names = set()
    for pad in children(fp, "pad"):
        net = child(pad, "net")
        if net and len(net) > 1 and net[1] not in {"", "unconnected"}:
            names.add(str(net[1]))
    return names


def world_box(local, rot, cx, cy, flip: bool):
    minx, miny, maxx, maxy = local
    if flip:
        minx, maxx = -maxx, -minx
    corners = [(minx, miny), (maxx, miny), (maxx, maxy), (minx, maxy)]
    theta = math.radians(rot)
    c, s = math.cos(theta), math.sin(theta)
    xs, ys = [], []
    for x, y in corners:
        xs.append(cx + x * c - y * s)
        ys.append(cy + x * s + y * c)
    return (min(xs), min(ys), max(xs), max(ys))


def overlap(a, b, gap: float) -> bool:
    return not (a[2] + gap <= b[0] or b[2] + gap <= a[0] or a[3] + gap <= b[1] or b[3] + gap <= a[1])


def inside(box) -> bool:
    slack = 0.02
    return box[0] >= EDGE - slack and box[1] >= EDGE - slack and box[2] <= BOARD - EDGE + slack and box[3] <= BOARD - EDGE + slack


def hits_hole(box, skip: bool) -> bool:
    if skip:
        return False
    for hx, hy in ((2.75, 2.75), (33.25, 2.75), (2.75, 33.25), (33.25, 33.25)):
        # Closest point of the box to the hole center.
        x = min(max(hx, box[0]), box[2])
        y = min(max(hy, box[1]), box[3])
        if (x - hx) ** 2 + (y - hy) ** 2 < HOLE_R ** 2:
            return True
    return False


class Board:
    def __init__(self):
        self.items = []

    def blocked(self, layer, box, gap, ignore_ref=None, skip_holes=False) -> bool:
        if not inside(box) or hits_hole(box, skip_holes):
            return True
        for item in self.items:
            if item["ref"] == ignore_ref:
                continue
            if item["layer"] not in {layer, "TH"} and layer != "TH":
                continue
            if layer == "TH" or item["layer"] == "TH":
                pass
            elif item["layer"] != layer:
                continue
            use_gap = max(gap, item["gap"])
            if overlap(box, item["box"], use_gap):
                return True
        return False

    def add(self, ref, layer, box, gap):
        self.items.append({"ref": ref, "layer": layer, "box": box, "gap": gap})


def load():
    tree = parse(PCB.read_text())
    parts = {}
    for fp in tree:
        if not (isinstance(fp, list) and fp and fp[0] == "footprint"):
            continue
        ref = prop(fp, "Reference")
        local = local_courtyard(fp) or pad_box(fp)
        side = child(fp, "layer")[1]
        parts[ref] = {
            "value": prop(fp, "Value") or "",
            "local": local,
            "side": "B" if side == "B.Cu" else "F",
            "th": has_through_hole(fp),
            "nets": pad_nets(fp),
        }
    return parts


def slot(parts, ref, x0, y0, x1, y1, toward):
    """Put ref inside a rectangle, opening toward N/S/E/W, as shallow as possible."""
    local = parts[ref]["local"]
    best = None
    for rot in (0, 90, 180, 270):
        box = world_box(local, rot, 0, 0, False)
        w, h = box[2] - box[0], box[3] - box[1]
        if w > (x1 - x0) or h > (y1 - y0):
            continue
        # Opening of USB is local +Y. For other parts, prefer the long side along the edge.
        score = h if toward in {"N", "S"} else w
        if best is None or score < best[0]:
            best = (score, rot, w, h, box)
    if best is None:
        raise SystemExit(f"{ref} does not fit in {(x0, y0, x1, y1)}")
    _, rot, w, h, box = best
    if toward == "S":
        cx, cy = (x0 + x1) / 2 - (box[0] + box[2]) / 2, y0 - box[1]
    elif toward == "N":
        cx, cy = (x0 + x1) / 2 - (box[0] + box[2]) / 2, y1 - box[3]
    elif toward == "E":
        cx, cy = x1 - box[2], (y0 + y1) / 2 - (box[1] + box[3]) / 2
    else:
        cx, cy = x0 - box[0], (y0 + y1) / 2 - (box[1] + box[3]) / 2
    # The box above was around 0,0. cx, cy is the translation of the origin.
    return cx, cy, rot


def main():
    parts = load()
    board = Board()
    placed = {}

    def put(ref, x, y, rot, side, gap=GAP, flip=None):
        info = parts[ref]
        target = side
        do_flip = info["side"] != target if flip is None else flip
        if info["th"] and target != info["side"]:
            target = info["side"]
            do_flip = False
        box = world_box(info["local"], rot, x, y, do_flip)
        layer = "TH" if info["th"] else target
        if board.blocked(layer, box, gap, ignore_ref=ref, skip_holes=ref.startswith("H")):
            return False
        board.add(ref, layer, box, gap)
        placed[ref] = {"x": round(x, 3), "y": round(y, 3), "rot": rot, "side": target, "flip": do_flip}
        return True

    def require(ref, x, y, rot, side, gap=GAP):
        if put(ref, x, y, rot, side, gap=gap):
            return
        info = parts[ref]
        do_flip = info["side"] != side
        box = world_box(info["local"], rot, x, y, do_flip)
        print(ref, "box", tuple(round(v, 2) for v in box), "inside", inside(box), "hole", hits_hole(box, False))
        for item in board.items:
            if overlap(box, item["box"], max(gap, item["gap"])):
                print("  hits", item["ref"], tuple(round(v, 2) for v in item["box"]), "gap", item["gap"])
        raise SystemExit(f"{ref} blocked")

    # Mounting holes stay on the 30.5 mm pattern. The drill is shrunk later.
    for ref, x, y in (("H1", 2.75, 2.75), ("H2", 33.25, 2.75), ("H3", 2.75, 33.25), ("H4", 33.25, 33.25)):
        # Courtyard circles are oversized for a 4 mm grommet. Collide on the hole radius instead.
        parts[ref]["local"] = (-1.7, -1.7, 1.7, 1.7)
        parts[ref]["th"] = True
        if not put(ref, x, y, 0, "F", gap=0.4):
            raise SystemExit(f"hole {ref} blocked")

    # Processor, shifted west and slightly north. The east edge holds USB.
    # The south edge holds the ESC and receiver. The north edge holds GNSS.
    require("U1", 14.6, 19.97, 0, "F", gap=0.3)
    require("J1", 30.7, 18.2, -90, "F", gap=0.2)
    require("J2", 11.2, 3.83, 0, "F", gap=0.2)
    require("J3", 22.8, 3.75, 0, "F", gap=0.2)
    require("J4", 15.2, 32.25, 0, "F", gap=0.2)
    require("U2", 10.0, 9.2, 0, "F")
    require("U3", 14.6, 9.25, 0, "F")
    require("L1", 3.15, 12.0, 0, "F")
    require("U9", 3.15, 17.6, 90, "F")
    require("U5", 3.15, 23.0, 0, "F", gap=0.4)
    require("U4", 25.6, 28.9, 90, "B")
    require("C72", 3.15, 16.8, 90, "B")
    require("U20", 8.6, 8.6, 0, "B", gap=0.25)
    require("C45", 12.0, 8.6, 90, "B", gap=0.25)
    # Dividers and bias parts for the sense switch, packed beside it before the
    # 1 mm keep-out is turned on. The keep-out then applies to everything else.
    sense_extra = [
        "R46", "R47", "R48", "R49", "R50", "R51", "R52", "R53", "R54", "R55",
        "R57", "R58", "C46", "C47", "C70", "C71",
    ]
    cursor_x, cursor_y, row_h = 13.6, 1.6, 0.0
    for ref in sense_extra:
        if ref in placed:
            continue
        local = parts[ref]["local"]
        width, height = local[2] - local[0], local[3] - local[1]
        if cursor_x + width > 21.6:
            cursor_x = 13.6
            cursor_y += row_h + 0.15
            row_h = 0.0
        require(ref, cursor_x - local[0], cursor_y - local[1], 0, "B", gap=0.1)
        cursor_x += width + 0.15
        row_h = max(row_h, height)
    for item in board.items:
        if item["ref"] in {"U20", "C45"}:
            item["gap"] = 1.0
    require("U30", 28.2, 10.6, 0, "B", gap=0.35)
    for index, ref in enumerate(("R1", "R2", "R3", "R4")):
        require(ref, 22.4 + index * 3.35, 7.3, 0, "B", gap=0.2)
    require("U31", 32.2, 10.6, 0, "B")

    # A back rectangle, clear of the flash and the reservoir, holds the test
    # points, the sense diode, the ideal diode, and the motor TVS parts.
    grid_refs = [ref for ref in parts if ref.startswith("TP")]
    grid_refs += ["U6", "D20", "D21", "D22", "D30", "D31", "D32", "D33", "R56", "R20", "R15", "R45", "R70", "R71", "C9", "C24", "C28"]
    grid_refs = [ref for ref in grid_refs if ref not in placed]
    grid_refs.sort(key=lambda ref: -((parts[ref]["local"][2] - parts[ref]["local"][0]) * (parts[ref]["local"][3] - parts[ref]["local"][1])))
    cursor_x, cursor_y, row_h = 6.4, 19.6, 0.0
    limit_x, limit_y = 22.2, 32.6
    for ref in grid_refs:
        local = parts[ref]["local"]
        width, height = local[2] - local[0], local[3] - local[1]
        if cursor_x + width > limit_x:
            cursor_x = 6.4
            cursor_y += row_h + 0.12
            row_h = 0.0
        if cursor_y + height > limit_y:
            break
        if not put(ref, cursor_x - local[0], cursor_y - local[1], 0, "B", gap=0.05):
            break
        cursor_x += width + 0.12
        row_h = max(row_h, height)

    # North back edge, behind the GNSS connector, before the general search fills it.
    north_x = 8.0
    for ref in ("TP3", "TP10", "TP24", "TP18", "TP14", "TP12", "TP23", "D1", "R22", "F1"):
        if ref not in parts or ref in placed:
            continue
        local = parts[ref]["local"]
        width, height = local[2] - local[0], local[3] - local[1]
        if north_x + width > 22.4:
            break
        origin_y = (BOARD - EDGE) - height
        if put(ref, north_x - local[0], origin_y - local[1], 0, "B", gap=0.05):
            north_x += width + 0.1

    anchors = dict(placed)
    signal_of = {}
    for ref, info in parts.items():
        signal_of[ref] = {net for net in info["nets"] if net not in POWER and not net.startswith("unconnected")}

    def prefer(ref):
        mine = signal_of[ref]
        best, score = (18.0, 18.0), -1
        for aref, pos in anchors.items():
            shared = len(mine & signal_of.get(aref, set()))
            if shared > score:
                score = shared
                best = (pos["x"], pos["y"])
        return best

    rest = [ref for ref in parts if ref not in placed]
    rest.sort(key=lambda ref: -(world_box(parts[ref]["local"], 0, 0, 0, False)[2]))

    unplaced = []
    offsets = [(0, 0)]
    for radius in range(1, 18):
        offsets += [(dx, radius) for dx in range(-radius, radius + 1)]
        offsets += [(dx, -radius) for dx in range(-radius, radius + 1)]
        offsets += [(radius, dy) for dy in range(-radius + 1, radius)]
        offsets += [(-radius, dy) for dy in range(-radius + 1, radius)]
    coarse = [(x, y) for x in range(2, 35) for y in range(2, 35)]
    for ref in rest:
        info = parts[ref]
        px, py = prefer(ref)
        sides = [info["side"]]
        if not info["th"] and ref[0] not in {"J", "H"}:
            sides.append("B" if info["side"] == "F" else "F")
        found = False

        def try_at(x, y, rot, side, do_flip):
            box = world_box(info["local"], rot, x, y, do_flip)
            layer = "TH" if info["th"] else side
            if board.blocked(layer, box, GAP):
                return False
            board.add(ref, layer, box, GAP)
            placed[ref] = {"x": round(x, 3), "y": round(y, 3), "rot": rot, "side": side, "flip": do_flip}
            return True

        for side in sides:
            do_flip = info["side"] != side
            for rot in (0, 90):
                for dx, dy in offsets:
                    x = min(BOARD - 2, max(2, px + dx * 0.75))
                    y = min(BOARD - 2, max(2, py + dy * 0.75))
                    if try_at(x, y, rot, side, do_flip):
                        found = True
                        break
                if found:
                    break
                for x, y in coarse:
                    if try_at(float(x), float(y), rot, side, do_flip):
                        found = True
                        break
                if found:
                    break
            if found:
                break
        if not found:
            unplaced.append(ref)

    still = []
    fine = [x / 2 for x in range(2, 70)]
    for ref in unplaced:
        info = parts[ref]
        gap = 0.02
        sides = ["B", "F"] if not info["th"] else [info["side"]]
        found = False
        for side in sides:
            do_flip = info["side"] != side
            for rot in (0, 90):
                for x in fine:
                    for y in fine:
                        box = world_box(info["local"], rot, x, y, do_flip)
                        layer = "TH" if info["th"] else side
                        if board.blocked(layer, box, gap):
                            continue
                        board.add(ref, layer, box, gap)
                        placed[ref] = {
                            "x": round(x, 3),
                            "y": round(y, 3),
                            "rot": rot,
                            "side": side,
                            "flip": do_flip,
                        }
                        found = True
                        break
                    if found:
                        break
                if found:
                    break
            if found:
                break
        if not found:
            still.append(ref)
    unplaced = still
    for item in board.items:
        item["gap"] = 0.0
    for ref, x, y, rot, side in (
        ("F1", 21.0, 5.5, 0, "B"),
        ("TP23", 24.5, 22.5, 0, "F"),
    ):
        if ref in placed:
            continue
        if put(ref, x, y, rot, side, gap=0):
            if ref in unplaced:
                unplaced.remove(ref)

    report = {
        "board_mm": BOARD,
        "placed": len(placed),
        "unplaced": unplaced,
        "positions": placed,
    }
    OUT.write_text(json.dumps(report, indent=2) + "\n")
    print(f"placed {len(placed)} unplaced {len(unplaced)}")
    print("unplaced", ", ".join(unplaced))
    for ref in ("U1", "U2", "U5", "U20", "U30", "J1", "J2", "J4", "R1", "C72", "U4"):
        print(ref, placed.get(ref))


def ref_near_sense(box, side, board) -> bool:
    if side != "B":
        return False
    for item in board.items:
        if item["ref"] == "U20" and overlap(box, item["box"], 0.0):
            return True
    return False


if __name__ == "__main__":
    main()
