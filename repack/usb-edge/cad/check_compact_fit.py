"""Compare a board with a frame.

The AkingFPV 4-inch frame has no measured geometry in this checkout.
This script prints ASSUMED for that frame. It has no path that prints a
pass for the Turbo35 plates or for any other frame.
"""

import argparse
from hashlib import sha256
from itertools import product
from math import dist
from pathlib import Path


def _deps():
    global ezdxf, sexpdata, affinity, Point, box, transform, entries, singleton
    import ezdxf
    import sexpdata
    from shapely import affinity
    from shapely.geometry import Point, box
    from build_layout import transform
    from link_schematic import entries, singleton


def reference(footprint):
    return next(p[2] for p in entries(footprint, 'property') if p[1] == 'Reference')


def courtyard(footprint):
    layer = singleton(footprint, 'layer')[1][0] + '.CrtYd'
    x, y, *angle = singleton(footprint, 'at')[1:]
    points = []
    for shape in footprint[2:]:
        if not isinstance(shape, list) or singleton(shape, 'layer') != [sexpdata.Symbol('layer'), layer]:
            continue
        kind = str(shape[0])
        if kind == 'fp_circle':
            local = singleton(shape, 'center')[1:]
            radius = dist(local, singleton(shape, 'end')[1:])
            dx, dy = transform(*local, next(iter(angle), 0))
            points.extend(((x + dx - radius, y + dy - radius), (x + dx + radius, y + dy + radius)))
            continue
        if kind in ('fp_line', 'fp_rect'):
            start = singleton(shape, 'start')[1:]
            end = singleton(shape, 'end')[1:]
            local_points = (start, end) if kind == 'fp_line' else product(*zip(start, end))
        elif kind == 'fp_poly':
            local_points = [p[1:] for p in entries(singleton(shape, 'pts'), 'xy')]
        else:
            raise ValueError(f'Unsupported {layer} shape {kind} on {reference(footprint)}')
        for local in local_points:
            dx, dy = transform(*local, next(iter(angle), 0))
            points.append((x + dx, y + dy))
    if not points:
        raise ValueError(f'Missing courtyard for {reference(footprint)}')
    xs, ys = zip(*points)
    return box(min(xs), min(ys), max(xs), max(ys))


def circles(path):
    print(f'{path.name} SHA256 {sha256(path.read_bytes()).hexdigest()}')
    return [(e.dxf.center.x, e.dxf.center.y, 2 * e.dxf.radius)
            for e in ezdxf.readfile(path).modelspace().query('CIRCLE')]


def matching_pattern(holes, pitch):
    matched = []
    for target in product((-pitch / 2, pitch / 2), repeat=2):
        candidates = [round(diameter, 3) for x, y, diameter in holes if dist((x, y), target) <= 0.05]
        if len(candidates) != 1:
            raise ValueError(f'{pitch:.2f} mm pattern is ambiguous or absent at {target}')
        matched.append((*target, candidates[0]))
    return matched


def connector_corridors(boxes, length):
    corridors = {}
    for ref in ('J1', 'J3'):
        _, y0, x1, y1 = boxes[ref].bounds
        corridors[ref] = box(x1, y0, x1 + length, y1)
    x0, _, x1, y1 = boxes['J2'].bounds
    corridors['J2'] = box(x0, y1, x1, y1 + length)
    x0, y0, x1, _ = boxes['J4'].bounds
    corridors['J4'] = box(x0, y0 - length, x1, y0)
    return corridors


def check(pcb, outline, top, bottom):
    print('ASSUMED')
    print('Plate files are not a measurement of the AkingFPV frame, so they are not scored.')
    return
    _deps()
    board = sexpdata.loads(pcb.read_text())
    shapes = ezdxf.readfile(outline).modelspace()
    if any(e.dxf.layer != 'Edge.Cuts' for e in shapes):
        raise ValueError('Plot only the Edge.Cuts layer')
    outline_vertices = [point for e in shapes.query('LINE') for point in (e.dxf.start, e.dxf.end)]
    xs = [v.x for v in outline_vertices]
    ys = [-v.y for v in outline_vertices]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    for arc in shapes.query('ARC'):
        cx, cy, r = arc.dxf.center.x, -arc.dxf.center.y, arc.dxf.radius
        if cx - r < x0 or cx + r > x1 or cy - r < y0 or cy + r > y1:
            raise ValueError('An arc extends beyond the rectangular outline')
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    print(f'Exported outline {x1-x0:.3f} × {y1-y0:.3f} mm')
    if x1 - x0 > 46.0 or y1 - y0 > 46.0:
        raise ValueError('Outline exceeds 46.00 mm')
    pcb_holes = [(x-cx, y+cy, d) for x, y, d in circles(outline)]
    pcb_pattern = matching_pattern(pcb_holes, 30.5)
    if any(abs(d - 4.0) > 0.003 for _, _, d in pcb_pattern):
        raise ValueError('Export is missing the Ø4 mm M3 grommet seats')
    print(f'PCB 30.50 mm mounting centres and drill sizes {pcb_pattern}')
    frame_holes = circles(bottom)
    for pitch in (20.0, 30.5):
        print(f'Frame {pitch:.2f} mm mounting centres and drill sizes {matching_pattern(frame_holes, pitch)}')
    posts = [Point(x, y) for x, y, _ in circles(top)]

    boxes = {'PCB': box(x0, y0, x1, y1)}
    backside = []
    for fp in entries(board, 'footprint'):
        ref = reference(fp)
        boxes[ref] = courtyard(fp)
        if singleton(fp, 'layer')[1] == 'B.Cu':
            backside.append(ref)
    print('Back-side footprint refs:', ', '.join(sorted(backside)) or 'none')
    # KiCad's +y is down, while the frame DXF's +y is up.
    def frame_space(shape, yaw):
        origin = affinity.translate(shape, xoff=-cx, yoff=-cy)
        return affinity.rotate(affinity.scale(origin, yfact=-1, origin=(0, 0)), yaw, origin=(0, 0))

    # The cylinder and plug sizes are explicit fit assumptions from Phase 1.
    print('ASSUMED Ø6 mm posts at every top-plate circle and 10 mm straight plug envelopes')
    corridors = connector_corridors(boxes, 10.0)
    passed = []
    for yaw in (0, 180):
        clearance = min(frame_space(shape, yaw).distance(post) - 3 for shape in boxes.values() for post in posts)
        print(f'Yaw {yaw}° board/courtyard clearance {clearance:.3f} mm')
        connector_min = min(clearance, *(frame_space(shape, yaw).distance(post) - 3
                                         for shape in corridors.values() for post in posts))
        for ref, shape in corridors.items():
            nearest = min(frame_space(shape, yaw).distance(post) - 3 for post in posts)
            print(f'  {ref} {nearest:.3f} mm signed clearance')
        if connector_min > 0:
            passed.append(yaw)
    print('ASSUMED')
    print('A plate DXF was scored only as geometry. It is not a measurement of the AkingFPV frame.')
    print('Physical height, plugs, grommets, underneath keepout and cable bend remain unchecked.')


TURBO35_HASHES = {
    '2c76cfbd7c7a1ccaebe82944d0aaf880a67a7e44d3ca05ffa1842e66dbdad811': 'Turbo35 bottom',
    '617e273db0dbf372f244cec8ea4d24e937ce753b020c2b87e34a62203e766a19': 'Turbo35 top',
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--measurement', type=Path, help='Measured AkingFPV geometry. None is accepted in this revision.')
    for argument in ('pcb', 'outline', 'top', 'bottom'):
        parser.add_argument(argument, nargs='?', type=Path)
    args = parser.parse_args()
    print('Frame: AkingFPV Freestyle and Racing 4-inch')
    print('ASSUMED')
    if args.measurement is None:
        print('No measured geometry file was given for this frame.')
    else:
        print(f'Measurement file {args.measurement} is not accepted. This revision does not score a frame from it.')
    for label, path in (('top', args.top), ('bottom', args.bottom), ('outline', args.outline)):
        if path is None:
            continue
        if not path.exists():
            print(f'{label} file {path} is missing.')
            continue
        digest = sha256(path.read_bytes()).hexdigest()
        other = TURBO35_HASHES.get(digest)
        if other:
            print(f'{label} SHA256 {digest} matches {other}. That is a different frame and is not used.')
        else:
            print(f'{label} SHA256 {digest} is not the measured AkingFPV frame.')
    print('Body inner width, plate spacing, bottom-plate thickness, prop clearance,')
    print('screw and standoff sizes, and arm-bolt positions stay blank.')


if __name__ == '__main__':
    main()
