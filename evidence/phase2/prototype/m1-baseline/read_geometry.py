"""Read pad, via, track, outline, silk, and courtyard geometry from a board.

Uses KiCad's pcbnew. A silk item past the outline is reported as silk.
A courtyard past the outline is reported as a placement fault.
"""

from __future__ import annotations

import json
import math
import sys

import pcbnew

TOL_MM = 0.01


def mm(value):
    return pcbnew.ToMM(value)


def outline_from_edge(board):
    for drawing in board.GetDrawings():
        if drawing.GetLayerName() != "Edge.Cuts":
            continue
        if drawing.GetClass() != "PCB_SHAPE":
            continue
        if drawing.GetShape() != pcbnew.SHAPE_T_RECT:
            continue
        start = drawing.GetStart()
        end = drawing.GetEnd()
        x0, x1 = sorted((mm(start.x), mm(end.x)))
        y0, y1 = sorted((mm(start.y), mm(end.y)))
        return x0, y0, x1, y1
    raise SystemExit("No Edge.Cuts rectangle")


def outside(x, y, outline):
    x0, y0, x1, y1 = outline
    return x < x0 - TOL_MM or x > x1 + TOL_MM or y < y0 - TOL_MM or y > y1 + TOL_MM


def bbox_outside(box, outline):
    corners = (
        (mm(box.GetLeft()), mm(box.GetTop())),
        (mm(box.GetRight()), mm(box.GetTop())),
        (mm(box.GetLeft()), mm(box.GetBottom())),
        (mm(box.GetRight()), mm(box.GetBottom())),
    )
    return [point for point in corners if outside(*point, outline)]


def courtyard_points(footprint, layer):
    poly = footprint.GetCourtyard(layer)
    points = []
    for index in range(poly.OutlineCount()):
        contour = poly.Outline(index)
        for point_index in range(contour.PointCount()):
            point = contour.CPoint(point_index)
            points.append((mm(point.x), mm(point.y)))
    return points


def silk_items(board):
    items = []
    for footprint in board.GetFootprints():
        candidates = [footprint.Reference(), footprint.Value(), *list(footprint.GraphicalItems())]
        for item in candidates:
            layer = item.GetLayerName()
            if "Silk" not in layer and "Silkscreen" not in layer:
                continue
            if hasattr(item, "IsVisible") and not item.IsVisible():
                continue
            text = item.GetText() if hasattr(item, "GetText") else item.GetClass()
            items.append((footprint.GetReference(), layer, text, item.GetBoundingBox()))
    for drawing in board.GetDrawings():
        layer = drawing.GetLayerName()
        if "Silk" not in layer and "Silkscreen" not in layer:
            continue
        text = drawing.GetText() if hasattr(drawing, "GetText") else drawing.GetClass()
        items.append(("board", layer, text, drawing.GetBoundingBox()))
    return items


def report(path):
    board = pcbnew.LoadBoard(path)
    tracks = list(board.GetTracks())
    vias = [track for track in tracks if track.GetClass() == "PCB_VIA"]
    segments = [track for track in tracks if track.GetClass() == "PCB_TRACK"]
    pads = list(board.GetPads())
    outline = outline_from_edge(board)
    x0, y0, x1, y1 = outline
    print(f"file {path}")
    print(f"pads {len(pads)}")
    print(f"vias {len(vias)}")
    print(f"segments {len(segments)}")
    print(f"other_tracks {len(tracks) - len(vias) - len(segments)}")
    print(f"outline {x0:.3f},{y0:.3f} to {x1:.3f},{y1:.3f} size {x1-x0:.3f} x {y1-y0:.3f} mm")
    positions = {}
    for footprint in board.GetFootprints():
        position = footprint.GetPosition()
        positions[footprint.GetReference()] = (mm(position.x), mm(position.y), footprint.GetOrientationDegrees())
    for ref in ("J1", "J2", "J3", "J4", "U1", "U2", "U5", "L1", "H1", "H2", "H3", "H4"):
        if ref in positions:
            x, y, angle = positions[ref]
            print(f"pos {ref} {x:.4f} {y:.4f} {angle:.1f}")
    if {"U1", "U2", "U5", "L1"} <= positions.keys():
        def distance(a, b):
            return math.dist(positions[a][:2], positions[b][:2])
        print(f"distance U2-U1 {distance('U2','U1'):.4f}")
        print(f"distance U2-L1 {distance('U2','L1'):.4f}")
        print(f"distance U2-U5 {distance('U2','U5'):.4f}")
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    for ref in ("H1", "H2", "H3", "H4"):
        if ref in positions:
            x, y, _ = positions[ref]
            print(f"hole {ref} from center {x-cx:.4f} {y-cy:.4f}")
    silk_faults = []
    for ref, layer, text, box in silk_items(board):
        if "B." not in layer and "Back" not in layer:
            continue
        points = bbox_outside(box, outline)
        if points:
            silk_faults.append((ref, layer, text, points))
    print(f"back_silk_past_edge {len(silk_faults)}")
    for ref, layer, text, points in silk_faults:
        shown = " ".join(f"({x:.3f},{y:.3f})" for x, y in points)
        print(f"SILK {ref} {layer} {text!r} {shown}")
    courtyard_faults = []
    for footprint in board.GetFootprints():
        for layer in (pcbnew.F_CrtYd, pcbnew.B_CrtYd):
            points = courtyard_points(footprint, layer)
            bad = [point for point in points if outside(*point, outline)]
            if bad:
                courtyard_faults.append((footprint.GetReference(), layer, bad))
    print(f"courtyard_past_edge {len(courtyard_faults)}")
    for ref, layer, points in courtyard_faults:
        shown = " ".join(f"({x:.3f},{y:.3f})" for x, y in points[:8])
        print(f"PLACEMENT {ref} layer {layer} {len(points)} points {shown}")


def opens(path):
    report_json = json.loads(open(path).read())
    counts = {}
    for item in report_json.get("unconnected_items", []):
        for endpoint in item.get("items", []):
            description = endpoint["description"]
            if "[" not in description:
                continue
            net = description.split("[", 1)[1].split("]", 1)[0]
            counts[net] = counts.get(net, 0) + 1
    # Each open is one missing connection. Counting both endpoints double-counts.
    # Report the net named on either endpoint, once per unconnected item.
    by_item = {}
    for item in report_json.get("unconnected_items", []):
        nets = []
        for endpoint in item.get("items", []):
            description = endpoint["description"]
            if "[" in description:
                nets.append(description.split("[", 1)[1].split("]", 1)[0])
        net = nets[0] if len(set(nets)) == 1 else "+".join(nets)
        by_item[net] = by_item.get(net, 0) + 1
    print("opens_by_net")
    for net, count in sorted(by_item.items(), key=lambda row: (-row[1], row[0])):
        print(f"  {net} {count}")
    print(f"opens_total {sum(by_item.values())}")
    kinds = {}
    for violation in report_json.get("violations", []):
        kind = violation.get("type", "unknown")
        kinds[kind] = kinds.get(kind, 0) + 1
    print("drc_types")
    for kind, count in sorted(kinds.items(), key=lambda row: (-row[1], row[0])):
        print(f"  {kind} {count}")
    print(f"drc_total {sum(kinds.values())}")
    print(f"parity {len(report_json.get('schematic_parity', []))}")
    for issue in report_json.get("schematic_parity", []):
        print(f"  PARITY {issue.get('type')} {issue.get('description')}")


if __name__ == "__main__":
    command = sys.argv[1]
    if command == "board":
        report(sys.argv[2])
    elif command == "opens":
        opens(sys.argv[2])
    else:
        raise SystemExit("use board or opens")
