"""Add the router's tracks to the 36 mm board. Existing vias stay."""

from __future__ import annotations

import json
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parent
PCB = ROOT / "cad" / "Quad-FC-RevC.kicad_pcb"
ROUTES = json.loads((ROOT / "evidence" / "routes.json").read_text())


def main() -> None:
    board = pcbnew.LoadBoard(str(PCB))
    layers = (pcbnew.F_Cu, pcbnew.B_Cu)
    added = 0
    for net, layer, start, end, width in ROUTES["traces"]:
        if abs(start[0] - end[0]) < 0.001 and abs(start[1] - end[1]) < 0.001:
            continue
        track = pcbnew.PCB_TRACK(board)
        track.SetStart(pcbnew.VECTOR2I_MM(start[0], start[1]))
        track.SetEnd(pcbnew.VECTOR2I_MM(end[0], end[1]))
        track.SetWidth(pcbnew.FromMM(width))
        track.SetLayer(layers[layer])
        track.SetNet(board.FindNet(net))
        board.Add(track)
        added += 1
    vias = 0
    for net, point in ROUTES["vias"]:
        via = pcbnew.PCB_VIA(board)
        via.SetPosition(pcbnew.VECTOR2I_MM(point[0], point[1]))
        via.SetWidth(pcbnew.FromMM(0.55))
        via.SetDrill(pcbnew.FromMM(0.3))
        via.SetNet(board.FindNet(net))
        board.Add(via)
        vias += 1
    board.Save(str(PCB))
    print(f"tracks {added} vias {vias}")


if __name__ == "__main__":
    main()
