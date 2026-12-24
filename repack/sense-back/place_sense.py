"""Place the sense circuit on the back at the open courtyard and route once.

Footprints are added to the board before they are flipped. A new track is
kept only when its centreline stays 0.16 mm clear of other-net copper.
"""

import math
import sys
import pcbnew

BOARD = "/Users/chintandedhia/100xDevs/flight-computer/ckd4real/repack/sense-back/cad/Quad-FC-RevB.kicad_pcb"
KICAD = "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LIB = "/Users/chintandedhia/100xDevs/flight-computer/ckd4real/repack/sense-back/cad/Quad_Libraries.pretty"
F, B = pcbnew.F_Cu, pcbnew.B_Cu
PHASE = sys.argv[1] if len(sys.argv) > 1 else "place"
HELD = {}


def mm(value):
    return pcbnew.ToMM(value)


def xy(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


def ensure(board, name):
    if name in HELD:
        return HELD[name]
    found = board.GetNetInfo().GetNetItem(name)
    if found is None or found.GetNetCode() <= 0:
        board.Add(pcbnew.NETINFO_ITEM(board, name))
        found = board.GetNetInfo().GetNetItem(name)
    HELD[name] = found
    return found


def add_track(board, net, layer, x1, y1, x2, y2):
    if math.hypot(x2 - x1, y2 - y1) < 0.02:
        return None
    track = pcbnew.PCB_TRACK(board)
    track.SetStart(xy(x1, y1))
    track.SetEnd(xy(x2, y2))
    track.SetWidth(pcbnew.FromMM(0.15))
    track.SetLayer(layer)
    track.SetNet(net)
    board.Add(track)
    return track


def add_via(board, net, x, y):
    via = pcbnew.PCB_VIA(board)
    via.SetPosition(xy(x, y))
    via.SetWidth(pcbnew.FromMM(0.55))
    via.SetDrill(pcbnew.FromMM(0.3))
    via.SetViaType(pcbnew.VIATYPE_THROUGH)
    via.SetLayerPair(F, B)
    via.SetNet(net)
    board.Add(via)
    return via


def load_fp(board, folder, name, fpid, ref, value, x, y, rot, nets):
    footprint = pcbnew.FootprintLoad(folder, name)
    footprint.SetPosition(xy(x, y))
    footprint.SetOrientation(pcbnew.EDA_ANGLE(rot, pcbnew.DEGREES_T))
    footprint.SetReference(ref)
    footprint.SetValue(value)
    footprint.SetFPIDAsString(fpid)
    board.Add(footprint)
    footprint.Flip(footprint.GetPosition(), pcbnew.FLIP_DIRECTION_LEFT_RIGHT)
    for pad in footprint.Pads():
        number = pad.GetNumber()
        if number and number in nets:
            pad.SetNet(ensure(board, nets[number]))
    return footprint


def foreign(board, name):
    points = []
    for track in board.GetTracks():
        if track.GetNetname() == name:
            continue
        if track.Type() == pcbnew.PCB_VIA_T:
            points.append((mm(track.GetPosition().x), mm(track.GetPosition().y), 0.275, None))
            continue
        x1, y1 = mm(track.GetStart().x), mm(track.GetStart().y)
        x2, y2 = mm(track.GetEnd().x), mm(track.GetEnd().y)
        steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.2))
        radius = mm(track.GetWidth()) / 2
        layer = track.GetLayer()
        for step in range(steps + 1):
            t = step / steps
            points.append((x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, radius, layer))
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if not pad.GetNumber() or pad.GetNetname() == name:
                continue
            radius = max(mm(pad.GetSize().x), mm(pad.GetSize().y)) / 2
            layer = B if pad.IsOnLayer(B) and not pad.IsOnLayer(F) else F
            points.append((mm(pad.GetPosition().x), mm(pad.GetPosition().y), radius, layer))
    return points


def clear(x1, y1, x2, y2, layer, obstacles):
    steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.1))
    need = 0.16 + 0.075
    for step in range(steps + 1):
        t = step / steps
        x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        if not (88.7 <= x <= 133.3 and 68.7 <= y <= 113.3):
            return False
        for ox, oy, radius, olayer in obstacles:
            if olayer not in (None, layer):
                continue
            if math.hypot(ox - x, oy - y) < radius + need:
                return False
    return True


def try_link(board, name, a, b, layer):
    obstacles = foreign(board, name)
    net = ensure(board, name)
    x1, y1 = a
    x2, y2 = b
    options = [
        [(x1, y1), (x2, y2)],
        [(x1, y1), (x2, y1), (x2, y2)],
        [(x1, y1), (x1, y2), (x2, y2)],
    ]
    for path in options:
        if all(clear(path[i][0], path[i][1], path[i + 1][0], path[i + 1][1], layer, obstacles) for i in range(len(path) - 1)):
            for i in range(len(path) - 1):
                add_track(board, net, layer, *path[i], *path[i + 1])
            return True
    return False


board = pcbnew.LoadBoard(BOARD)
for name in (
    "SENSE_EN", "SENSE_FAULT_N", "VBAT_SENSE_IN", "ESC_CURR_IN", "VBAT_DIV_MID", "VBAT_PRE",
    "VBAT_BIAS", "IMON_PRE", "IMON_BIAS", "VMON_SW", "IMON_SW", "VMON_ADC", "IMON_ADC", "VDD", "GND",
):
    ensure(board, name)

if PHASE == "nets":
    for number, name in (("4", "SENSE_EN"), ("5", "SENSE_FAULT_N")):
        pad = next(p for p in board.FindFootprintByReference("U1").Pads() if p.GetNumber() == number)
        pad.SetNet(HELD[name])
    for ref, name in (("TP10", "VBAT_SENSE_IN"), ("TP11", "ESC_CURR_IN")):
        footprint = board.FindFootprintByReference(ref)
        footprint.SetValue(name)
        next(p for p in footprint.Pads() if p.GetNumber() == "1").SetNet(HELD[name])
    for track in list(board.GetTracks()):
        if track.GetNetname() in ("VMON_ADC", "IMON_ADC"):
            board.Remove(track)
    pcbnew.SaveBoard(BOARD, board)
    raise SystemExit(0)

PARTS = [
    ("U20", LIB, "ADI_CP-10-16", "Quad_Libraries:ADI_CP-10-16", "ADG7421FBCPZ-RL7", 92.5, 80.0, 0,
     {"1": "VBAT_PRE", "2": "IMON_PRE", "3": "SENSE_FAULT_N", "4": "GND", "5": "VDD",
      "6": "GND", "7": "SENSE_EN", "8": "SENSE_EN", "9": "IMON_SW", "10": "VMON_SW"}),
    ("D20", f"{KICAD}/Package_TO_SOT_SMD.pretty", "SOT-363_SC-70-6", "Package_TO_SOT_SMD:SOT-363_SC-70-6",
     "BAV199S-QZ", 90.0, 76.0, 0, {"1": "VDD", "3": "IMON_BIAS", "4": "VDD", "6": "VBAT_BIAS"}),
    ("R45", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "56k2 0.1%", 96.2, 74.5, 90, {"1": "VBAT_SENSE_IN", "2": "VBAT_DIV_MID"}),
    ("R46", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "56k2 0.1%", 96.2, 77.4, 90, {"1": "VBAT_DIV_MID", "2": "VBAT_PRE"}),
    ("R47", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "10k 0.1%", 96.2, 83.2, 90, {"1": "VBAT_PRE", "2": "GND"}),
    ("R49", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "15k 0.1%", 99.2, 74.5, 90, {"1": "ESC_CURR_IN", "2": "IMON_PRE"}),
    ("R50", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "27k4 0.1%", 99.2, 77.4, 90, {"1": "IMON_PRE", "2": "GND"}),
    ("R48", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "100k 1%", 99.2, 83.2, 90, {"1": "VBAT_BIAS", "2": "VBAT_PRE"}),
    ("R51", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "100k 1%", 96.2, 86.2, 90, {"1": "IMON_BIAS", "2": "IMON_PRE"}),
    ("R56", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "100k 1%", 99.2, 86.2, 90, {"1": "SENSE_EN", "2": "GND"}),
    ("R57", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "10k 1%", 96.2, 89.2, 90, {"1": "VDD", "2": "SENSE_FAULT_N"}),
    ("R52", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "4k7 1%", 102.4, 84.5, 0, {"1": "VMON_SW", "2": "VMON_ADC"}),
    ("R53", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "4k7 1%", 102.4, 87.5, 0, {"1": "IMON_SW", "2": "IMON_ADC"}),
    ("R54", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "100k 1%", 105.6, 84.5, 90, {"1": "VMON_ADC", "2": "GND"}),
    ("R55", f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
     "100k 1%", 105.6, 87.5, 90, {"1": "IMON_ADC", "2": "GND"}),
    ("C45", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 90.0, 83.5, 0, {"1": "VDD", "2": "GND"}),
    ("C46", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 102.4, 81.2, 0, {"1": "VMON_ADC", "2": "GND"}),
    ("C47", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 105.6, 81.2, 0, {"1": "IMON_ADC", "2": "GND"}),
]

if PHASE == "place":
    for ref, folder, name, fpid, value, x, y, rot, nets in PARTS:
        print("place", ref, flush=True)
        load_fp(board, folder, name, fpid, ref, value, x, y, rot, nets)
    switch = board.FindFootprintByReference("U20")
    cx, cy = mm(switch.GetPosition().x), mm(switch.GetPosition().y)
    for pad in switch.Pads():
        if not pad.GetNumber() or not pad.GetNetname() or pad.GetNetname().startswith("unconnected"):
            continue
        px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        dx, dy = px - cx, py - cy
        length = math.hypot(dx, dy) or 1
        ex, ey = px + dx / length * 1.3, py + dy / length * 1.3
        add_track(board, ensure(board, pad.GetNetname()), B, px, py, ex, ey)
        add_via(board, ensure(board, pad.GetNetname()), ex, ey)
    pcbnew.SaveBoard(BOARD, board)
    raise SystemExit(0)

# One route. Link same-net pads on the back with a clear straight or L path.
failed = []
groups = {}
for footprint in board.GetFootprints():
    for pad in footprint.Pads():
        net_name = pad.GetNetname()
        if not net_name or net_name.startswith("unconnected"):
            continue
        if pad.IsOnLayer(B) and not pad.IsOnLayer(F):
            groups.setdefault(net_name, []).append((mm(pad.GetPosition().x), mm(pad.GetPosition().y)))
for name, points in groups.items():
    if name in ("GND", "VDD") or len(points) < 2:
        continue
    pending = points[1:]
    joined = [points[0]]
    while pending:
        src, index, _dist = min(
            ((a, i, math.hypot(a[0] - b[0], a[1] - b[1])) for a in joined for i, b in enumerate(pending)),
            key=lambda item: item[2],
        )
        if try_link(board, name, src, pending[index], B):
            joined.append(pending.pop(index))
        else:
            failed.append((name, src, pending.pop(index)))
pcbnew.SaveBoard(BOARD, board)
print("failed", len(failed))
for item in failed:
    print(" ", item)
