"""Plot independently checked candidate copper and native KiCad open endpoints."""

import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
from matplotlib import pyplot as plt
from matplotlib.patches import Circle, Rectangle
import sexpdata

from build_layout import transform
from link_schematic import entries, singleton


def render(board_path, report_path, destination, title):
    board = sexpdata.loads(board_path.read_text())
    report = json.loads(report_path.read_text())
    figure, axis = plt.subplots(figsize=(12, 10), layout='constrained')
    axis.set_facecolor('#f4f6f7')
    for track in entries(board, 'segment'):
        start, end = singleton(track, 'start')[1:], singleton(track, 'end')[1:]
        layer = singleton(track, 'layer')[1]
        if layer not in ('F.Cu', 'B.Cu'):
            continue
        axis.plot((start[0], end[0]), (start[1], end[1]),
                  color='#bc654e' if layer == 'F.Cu' else '#487ca8',
                  linewidth=max(.35, singleton(track, 'width')[1] * 3), alpha=.7, zorder=2)
    for via in entries(board, 'via'):
        x, y = singleton(via, 'at')[1:3]
        axis.add_patch(Circle((x, y), singleton(via, 'size')[1]/2,
                              fc='#737d84', ec='none', alpha=.55, zorder=3))
    for fp in entries(board, 'footprint'):
        x, y, *angle = singleton(fp, 'at')[1:]
        for pad in entries(fp, 'pad'):
            at, size, layers = singleton(pad, 'at'), singleton(pad, 'size'), singleton(pad, 'layers')
            if not at or not size or not layers:
                continue
            # Backside local y follows the board's saved flipped-footprint coordinates.
            dx, dy = transform(*at[1:3], next(iter(angle), 0))
            w, h = size[1:3]
            pad_angle = next(iter(at[3:]), next(iter(angle), 0))
            if round(pad_angle) % 180:
                w, h = h, w
            color = '#d3a08b' if 'F.Cu' in layers else '#87a9c4'
            axis.add_patch(Rectangle((x+dx-w/2, y+dy-h/2), w, h,
                                     fc=color, ec='none', alpha=.55, zorder=1))
    for number, item in enumerate(report['unconnected_items'], 1):
        a, b = [v['pos'] for v in item['items']]
        axis.plot((a['x'], b['x']), (a['y'], b['y']), '--', color='#b20045', linewidth=1.2, zorder=4)
        for endpoint, suffix in ((a, 'a'), (b, 'b')):
            axis.plot(endpoint['x'], endpoint['y'], 'o', color='#b20045', markersize=3, zorder=5)
            axis.annotate(f'{number}{suffix}', (endpoint['x'], endpoint['y']),
                          xytext=(3, 3), textcoords='offset points', fontsize=7, color='#740029', zorder=6)
    axis.set(xlim=(88, 134), ylim=(114, 68), xlabel='X (mm)', ylabel='Y (mm)', title=title)
    axis.set_aspect('equal')
    axis.text(.01, -.09, 'Red = front copper   Blue = back copper   Magenta = KiCad reported airwire',
              transform=axis.transAxes, fontsize=10)
    figure.savefig(destination, dpi=180)
    plt.close(figure)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('board', type=Path)
    parser.add_argument('report', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('title')
    args = parser.parse_args()
    render(args.board, args.report, args.output, args.title)
