"""Repack the copied Rev C board into a 36 mm outline.

The schematic is unchanged. Old copper is removed because it belonged to the
46 mm placement. Mounting holes stay on the 30.5 mm pattern and the drill
shrinks so the hole is not larger than the remaining edge.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

PCB = Path(__file__).resolve().parents[1] / "fc-36" / "cad" / "Quad-FC-RevC.kicad_pcb"

# Same center as the 46 mm board: (88+134)/2, (68+114)/2.
CX, CY = 111.0, 91.0
HALF = 18.0
EDGE = (CX - HALF, CY - HALF, CX + HALF, CY + HALF)  # 93, 73, 129, 109
MARGIN = 0.7


def tokenize(data: str) -> list[str]:
    return re.findall(r"\(|\)|\"(?:\\.|[^\"])*\"|[^\s()]+", data)


def parse(data: str) -> list:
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

    tree, i = read(0)
    if i != len(tokens):
        raise SystemExit(f"parser stopped at {i} of {len(tokens)}")
    return tree


def dump(node) -> str:
    if isinstance(node, list):
        return "(" + " ".join(dump(x) for x in node) + ")"
    text = str(node)
    if text == "" or re.search(r"[\s()\"]", text):
        return '"' + text.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return text


def child(node: list, name: str):
    for item in node:
        if isinstance(item, list) and item and item[0] == name:
            return item
    return None


def children(node: list, name: str):
    return [item for item in node if isinstance(item, list) and item and item[0] == name]


def num(text: str) -> float:
    return float(text)


def prop(node: list, key: str) -> str | None:
    for item in node:
        if isinstance(item, list) and item and item[0] == "property" and len(item) > 2 and item[1] == key:
            return item[2]
    return None


def at_of(node: list) -> list | None:
    return child(node, "at")


def rot_deg(at: list) -> float:
    return num(at[3]) if len(at) > 3 else 0.0


def rotate(x: float, y: float, deg: float) -> tuple[float, float]:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return x * c - y * s, x * s + y * c


def pad_layers(pad: list) -> set[str]:
    layers = child(pad, "layers")
    if not layers:
        return {"F.Cu"}
    names = set()
    for item in layers[1:]:
        if item in {"F.Cu", "*.Cu"}:
            names.add("F.Cu")
        if item in {"B.Cu", "*.Cu"}:
            names.add("B.Cu")
    return names or {"F.Cu"}


def pad_world_box(fp: list) -> tuple[float, float, float, float] | None:
    boxes = pad_boxes_by_layer(fp)
    pts = [b for boxes in boxes.values() for b in (boxes,)]
    if not pts:
        at = at_of(fp)
        ox, oy = num(at[1]), num(at[2])
        return (ox - 1, oy - 1, ox + 1, oy + 1)
    return (
        min(b[0] for b in pts),
        min(b[1] for b in pts),
        max(b[2] for b in pts),
        max(b[3] for b in pts),
    )


def pad_boxes_by_layer(fp: list) -> dict[str, tuple[float, float, float, float]]:
    at = at_of(fp)
    if at is None:
        return {}
    ox, oy, deg = num(at[1]), num(at[2]), rot_deg(at)
    acc: dict[str, list[float]] = {}
    for pad in children(fp, "pad"):
        pat = at_of(pad)
        size = child(pad, "size")
        if pat is None or size is None:
            continue
        lx, ly = num(pat[1]), num(pat[2])
        prad = rot_deg(pat)
        w, h = num(size[1]), num(size[2])
        corners = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        xs, ys = [], []
        for cx, cy in corners:
            rx, ry = rotate(cx, cy, prad)
            wx, wy = rotate(lx + rx, ly + ry, deg)
            xs.append(ox + wx)
            ys.append(oy + wy)
        box = (min(xs), min(ys), max(xs), max(ys))
        for layer in pad_layers(pad):
            acc.setdefault(layer, []).append(box)
    out = {}
    for layer, boxes in acc.items():
        out[layer] = (
            min(b[0] for b in boxes),
            min(b[1] for b in boxes),
            max(b[2] for b in boxes),
            max(b[3] for b in boxes),
        )
    return out


def shift(fp: list, dx: float, dy: float) -> None:
    at = at_of(fp)
    at[1] = f"{num(at[1]) + dx:.4f}"
    at[2] = f"{num(at[2]) + dy:.4f}"


def inside_delta(box) -> tuple[float, float]:
    x0, y0, x1, y1 = box
    xmin, ymin, xmax, ymax = (
        EDGE[0] + MARGIN,
        EDGE[1] + MARGIN,
        EDGE[2] - MARGIN,
        EDGE[3] - MARGIN,
    )
    dx = dy = 0.0
    if x0 < xmin:
        dx = xmin - x0
    elif x1 > xmax:
        dx = xmax - x1
    if y0 < ymin:
        dy = ymin - y0
    elif y1 > ymax:
        dy = ymax - y1
    return dx, dy


def overlap(a, b) -> tuple[float, float]:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    ix = min(ax1, bx1) - max(ax0, bx0)
    iy = min(ay1, by1) - max(ay0, by0)
    if ix <= 0 or iy <= 0:
        return 0.0, 0.0
    return ix, iy


def main() -> None:
    tree = parse(PCB.read_text())
    # Drop copper that was routed for the 46 mm board.
    tree[:] = [
        item
        for item in tree
        if not (isinstance(item, list) and item and item[0] in {"segment", "via", "arc", "zone"})
    ]
    title = child(tree, "title_block")
    if title:
        rev = child(title, "rev")
        if rev:
            rev[1] = "36mm"
        ttl = child(title, "title")
        if ttl:
            ttl[1] = "Quad-FC 36 mm placement copy"

    for item in tree:
        if isinstance(item, list) and item and item[0] == "gr_rect":
            layer = child(item, "layer")
            if layer and layer[1] == "Edge.Cuts":
                child(item, "start")[1:] = [f"{EDGE[0]:.4f}", f"{EDGE[1]:.4f}"]
                child(item, "end")[1:] = [f"{EDGE[2]:.4f}", f"{EDGE[3]:.4f}"]

    fps = [item for item in tree if isinstance(item, list) and item and item[0] == "footprint"]
    holes = []
    parts = []
    for fp in fps:
        name = fp[1] if len(fp) > 1 else ""
        if "MountingHole" in name:
            holes.append(fp)
        else:
            parts.append(fp)

    for fp in holes:
        for pad in children(fp, "pad"):
            size = child(pad, "size")
            drill = child(pad, "drill")
            if size:
                size[1], size[2] = "3.2", "3.2"
            if drill and not isinstance(drill[1], list):
                drill[1] = "3.2"
        for circ in children(fp, "fp_circle"):
            end = child(circ, "end")
            layer = child(circ, "layer")
            if end and layer:
                end[1] = "2.0" if layer[1] == "F.CrtYd" else "1.6"
                end[2] = "0"
        value = None
        for item in fp:
            if isinstance(item, list) and item and item[0] == "property" and item[1] == "Value":
                item[2] = "3.2 mm hole"

    # Move only the parts whose pads cross the new edge. One inward
    # shift preserves the middle of the old placement. Pushing parts
    # apart inside 36 mm piled them on top of each other.
    for _ in range(4):
        for fp in parts:
            box = pad_world_box(fp)
            dx, dy = inside_delta(box)
            if dx or dy:
                shift(fp, dx, dy)

    outside = []
    overlaps = 0
    layered = []
    for fp in parts:
        box = pad_world_box(fp)
        layered.append((prop(fp, "Reference") or "?", pad_boxes_by_layer(fp)))
        dx, dy = inside_delta(box)
        if abs(dx) > 0.05 or abs(dy) > 0.05:
            outside.append((prop(fp, "Reference") or "?", box, dx, dy))
    for i in range(len(layered)):
        for j in range(i + 1, len(layered)):
            for layer in set(layered[i][1]) & set(layered[j][1]):
                ix, iy = overlap(layered[i][1][layer], layered[j][1][layer])
                if ix > 0.05 and iy > 0.05:
                    overlaps += 1

    PCB.write_text(dump(tree) + "\n")
    report = PCB.with_name("placement-36.txt")
    lines = [
        f"outline {EDGE[0]:.2f},{EDGE[1]:.2f} to {EDGE[2]:.2f},{EDGE[3]:.2f} (36 x 36 mm)",
        f"parts {len(parts)} holes {len(holes)}",
        f"pad-boxes still outside {len(outside)}",
        f"pad-box overlaps {overlaps}",
        "old copper removed",
        "hole drill 3.2 mm",
    ]
    for ref, box, dx, dy in outside[:30]:
        lines.append(f"outside {ref} box {box[0]:.2f},{box[1]:.2f}..{box[2]:.2f},{box[3]:.2f} need {dx:.2f},{dy:.2f}")
    report.write_text("\n".join(lines) + "\n")
    print("\n".join(lines[:8]))


if __name__ == "__main__":
    main()
