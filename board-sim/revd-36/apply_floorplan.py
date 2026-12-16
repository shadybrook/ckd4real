"""Write the 36 mm placement onto the copied Rev C board.

Copper from the 46 mm board is removed. The schematic is not edited.
"""

from __future__ import annotations

import json
from pathlib import Path

import pcbnew

ROOT = Path(__file__).resolve().parent
PCB = ROOT / "cad" / "Quad-FC-RevC.kicad_pcb"
PLACEMENT = json.loads((ROOT / "evidence" / "floorplan-1.json").read_text())["positions"]


def mm(x: float, y: float):
    return pcbnew.VECTOR2I_MM(x, y)


def log(message: str) -> None:
    with (ROOT / "evidence" / "apply.log").open("a") as handle:
        handle.write(message + "\n")


def main() -> None:
    (ROOT / "evidence" / "apply.log").write_text("")
    log("load")
    board = pcbnew.LoadBoard(str(PCB))
    log("loaded")
    for ref, place in PLACEMENT.items():
        footprint = board.FindFootprintByReference(ref)
        if footprint is None or not hasattr(footprint, "GetLayer"):
            log(f"bad ref {ref} type {type(footprint)}")
            raise SystemExit(f"missing {ref}")
        want_back = place["side"] == "B"
        if (footprint.GetLayer() == pcbnew.B_Cu) != want_back:
            footprint.Flip(footprint.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
        footprint.SetOrientationDegrees(place["rot"])
        footprint.SetPosition(mm(place["x"], place["y"]))
        if ref.startswith("H"):
            for pad in footprint.Pads():
                pad.SetDrillSize(mm(3.2, 3.2))
                pad.SetSize(mm(3.2, 3.2))
            for graphic in footprint.GraphicalItems():
                if graphic.GetLayerName() in {"F.Courtyard", "B.Courtyard"} and graphic.GetShape() == 3:
                    graphic.SetRadius(pcbnew.FromMM(2.2))

    # Thermal vias in the AP7361C exposed pad. The pad is centered on U5.
    log("placed")
    for track in list(board.GetTracks()):
        board.Remove(track)
    while board.GetAreaCount():
        board.Remove(board.GetArea(0))
    log("copper removed")
    ground = board.FindNet("GND")
    origin = PLACEMENT["U5"]
    for dx in (-0.35, 0.35):
        for dy in (-0.50, 0.50):
            via = pcbnew.PCB_VIA(board)
            via.SetPosition(mm(origin["x"] + dx, origin["y"] + dy))
            via.SetWidth(pcbnew.FromMM(0.6))
            via.SetDrill(pcbnew.FromMM(0.3))
            via.SetNet(ground)
            board.Add(via)
    log("vias")
    log("save")
    board.Save(str(PCB))
    text = PCB.read_text()
    text = text.replace("(start 88 68)", "(start 0 0)", 1).replace("(end 134 114)", "(end 36 36)", 1)
    text = text.replace(
        '(title "Quadcopter flight controller - routing study")',
        '(title "Quad-FC 36 mm")',
        1,
    ).replace('(rev "B")', '(rev "D")', 1)
    zones = """
	(zone
		(net "GND")
		(layer "In1.Cu")
		(uuid "11111111-1111-4111-8111-111111111111")
		(name "GND-IN1")
		(hatch edge 0.5)
		(priority 0)
		(connect_pads (clearance 0.2))
		(min_thickness 0.2)
		(fill yes (thermal_gap 0.25) (thermal_bridge_width 0.35))
		(polygon (pts (xy 0.6 0.6) (xy 35.4 0.6) (xy 35.4 35.4) (xy 0.6 35.4)))
	)
	(zone
		(net "VDD")
		(layer "In2.Cu")
		(uuid "22222222-2222-4222-8222-222222222222")
		(name "VDD-IN2")
		(hatch edge 0.5)
		(priority 0)
		(connect_pads (clearance 0.2))
		(min_thickness 0.2)
		(fill yes (thermal_gap 0.25) (thermal_bridge_width 0.35))
		(polygon (pts (xy 0.6 0.6) (xy 35.4 0.6) (xy 35.4 35.4) (xy 0.6 35.4)))
	)
	(zone
		(net "GND")
		(layer "B.Cu")
		(uuid "33333333-3333-4333-8333-333333333333")
		(name "GND-BACK")
		(hatch edge 0.5)
		(priority 1)
		(connect_pads (clearance 0.2))
		(min_thickness 0.2)
		(fill yes (thermal_gap 0.25) (thermal_bridge_width 0.35))
		(polygon (pts (xy 0.6 0.6) (xy 35.4 0.6) (xy 35.4 35.4) (xy 0.6 35.4)))
	)
"""
    if not text.rstrip().endswith(")"):
        raise SystemExit("board file did not end with a list")
    text = text.rstrip()[:-1] + zones + ")\n"
    PCB.write_text(text)
    log("saved")
    print("saved", PCB)


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        log(f"ERROR {type(exc).__name__}: {exc}")
        raise
