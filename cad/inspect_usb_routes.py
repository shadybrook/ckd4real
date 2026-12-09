"""Read both USB-C orientations' PCB copper paths from native KiCad data."""
from collections import defaultdict
from heapq import heappop, heappush
from math import dist
from pathlib import Path
import sys

import sexpdata as sx

from build_layout import transform
from link_schematic import entries, singleton


def node(x, y, layer):
    return round(x, 3), round(y, 3), layer


def graph(board, signal):
    links = defaultdict(list)
    for track in entries(board, 'segment'):
        if singleton(track, 'net')[-1] != signal:
            continue
        first = singleton(track, 'start')[1:]
        second = singleton(track, 'end')[1:]
        layer = singleton(track, 'layer')[1]
        length = dist(first, second)
        a, b = node(*first, layer), node(*second, layer)
        links[a].append((b, length, 0))
        links[b].append((a, length, 0))
    for via in entries(board, 'via'):
        if singleton(via, 'net')[-1] != signal:
            continue
        centre = singleton(via, 'at')[1:]
        a, b = [node(*centre, layer) for layer in singleton(via, 'layers')[1:]]
        links[a].append((b, 0.0, 1))
        links[b].append((a, 0.0, 1))
    return links


def terminal(board, reference, number, nodes):
    for footprint in entries(board, 'footprint'):
        ref = next(p[2] for p in entries(footprint, 'property') if p[1] == 'Reference')
        if ref != reference:
            continue
        p = next(p for p in entries(footprint, 'pad') if p[1] == number)
        x, y, *angles = singleton(footprint, 'at')[1:]
        dx, dy = transform(*singleton(p, 'at')[1:3], next(iter(angles), 0))
        pin = node(x + dx, y + dy, 'F.Cu')
        # The path definition deliberately requires a track at each pad centre.
        if pin not in nodes:
            raise ValueError(f'{reference}.{number} centre {pin} is not a trace endpoint')
        return pin
    raise ValueError(f'Missing {reference}')


def shortest(links, start, end):
    queue = [(0.0, start, 0.0, 0, (start,))]
    visited = set()
    while queue:
        cost, here, length, vias, path = heappop(queue)
        if here in visited:
            continue
        visited.add(here)
        if here == end:
            return length, vias, path
        for follow, step_length, step_vias in links[here]:
            # Nominal through-board height is only a path cost, not impedance evidence.
            if follow not in visited:
                heappush(queue, (cost + step_length + 1.6 * step_vias,
                                  follow, length + step_length, vias + step_vias,
                                  (*path, follow)))
    raise ValueError(f'No copper path from {start} to {end}')


def inspect(pcb):
    board = sx.loads(pcb.read_text())
    paths = {}
    print(pcb.name)
    print('Rounded graph resolution 0.001 mm. Planar centreline lengths omit vias and connector package.')
    for signal, pads, mcu_pin in (('USB_DP', ('A6', 'B6'), '71'), ('USB_DM', ('A7', 'B7'), '70')):
        links = graph(board, signal)
        end = terminal(board, 'U1', mcu_pin, links)
        for pad in pads:
            start = terminal(board, 'J1', pad, links)
            length, transitions, path = shortest(links, start, end)
            widths = {singleton(t, 'width')[1] for t in entries(board, 'segment')
                      if singleton(t, 'net')[-1] == signal}
            paths[pad] = length, transitions
            print(f'{signal:6} J1.{pad} to U1.{mcu_pin}: {length:.3f} mm planar, '
                  f'{transitions} through-board transitions, widths {sorted(widths)} mm')
            print('   ',path)
    for orientation in ('A', 'B'):
        dp,dm=(paths[orientation+k] for k in ('6','7'))
        mismatch=abs(dp[0]-dm[0])
        print(f'Orientation {orientation} planar mismatch: {mismatch:.3f} mm, '
              f'via transition difference {abs(dp[1]-dm[1])}')
        if sys.argv[1]=='--require-match' and (mismatch>.5 or dp[1]!=dm[1]):
            raise ValueError(f'Orientation {orientation} fails geometry screening')


if __name__=='__main__':
    inspect(Path(sys.argv[-1]))
