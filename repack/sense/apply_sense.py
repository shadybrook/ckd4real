"""West-side sense repack on a copy of the verified board.

Moves only the back-side NRST and VDDA copper that crosses the new switch
courtyard, reserves a straight escape off every ADG7421F pad, then routes
the new nets once. Footprints already on the board are not moved.
"""

import math
import pcbnew

BOARD = "/Users/chintandedhia/100xDevs/flight-computer/ckd4real/repack/sense/cad/Quad-FC-RevB.kicad_pcb"
KICAD = "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/footprints"
LIB = "/Users/chintandedhia/100xDevs/flight-computer/ckd4real/repack/sense/cad/Quad_Libraries.pretty"
F, B = pcbnew.F_Cu, pcbnew.B_Cu

# Switch courtyard plus the pad-end escapes, in board millimetres.
RESERVED = (97.4, 88.2, 101.0, 92.2)


def mm(value):
    return pcbnew.ToMM(value)


def xy(x, y):
    return pcbnew.VECTOR2I(pcbnew.FromMM(x), pcbnew.FromMM(y))


HELD = {}


def ensure(board, name):
    if name in HELD:
        return HELD[name]
    found = board.GetNetInfo().GetNetItem(name)
    if found is None or found.GetNetCode() <= 0:
        board.Add(pcbnew.NETINFO_ITEM(board, name))
        found = board.GetNetInfo().GetNetItem(name)
    HELD[name] = found
    return found


def set_pad(board, ref, number, name):
    pad = next(pad for pad in board.FindFootprintByReference(ref).Pads() if pad.GetNumber() == number)
    pad.SetNet(ensure(board, name))


def hits(x1, y1, x2, y2, rect):
    x0, y0, x1r, y1r = rect
    steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.1))
    for step in range(steps + 1):
        t = step / steps
        x, y = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        if x0 <= x <= x1r and y0 <= y <= y1r:
            return True
    return False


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


def detour(board, net):
    name = net.GetNetname()
    removed = []
    for track in list(board.GetTracks()):
        if track.Type() == pcbnew.PCB_VIA_T or track.GetNetname() != name or track.GetLayer() != B:
            continue
        x1, y1 = mm(track.GetStart().x), mm(track.GetStart().y)
        x2, y2 = mm(track.GetEnd().x), mm(track.GetEnd().y)
        if hits(x1, y1, x2, y2, RESERVED):
            removed.append((x1, y1, x2, y2))
            board.Remove(track)
    south = RESERVED[3] + 0.7
    for x1, y1, x2, y2 in removed:
        add_track(board, net, B, x1, y1, x1, south)
        add_track(board, net, B, x1, south, x2, south)
        add_track(board, net, B, x2, south, x2, y2)
    print(name, "detoured", len(removed), "segments")


def load_fp(folder, name, fpid, ref, value, x, y, rot, nets, board):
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


def escape(board, footprint):
    center = footprint.GetPosition()
    cx, cy = mm(center.x), mm(center.y)
    for pad in footprint.Pads():
        if not pad.GetNumber() or pad.GetNetname().startswith("unconnected") or not pad.GetNetname():
            continue
        px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
        dx, dy = px - cx, py - cy
        length = math.hypot(dx, dy) or 1
        ex, ey = px + dx / length * 1.15, py + dy / length * 1.15
        add_track(board, pad.GetNet(), B, px, py, ex, ey)


import sys
PHASE = sys.argv[1] if len(sys.argv) > 1 else "route"
board = pcbnew.LoadBoard(BOARD)
for name in (
    "NRST", "VDDA", "GND", "VDD", "SENSE_EN", "SENSE_FAULT_N", "VBAT_SENSE_IN", "ESC_CURR_IN",
    "VBAT_DIV_MID", "VBAT_PRE", "VBAT_BIAS", "IMON_PRE", "IMON_BIAS", "VMON_SW", "IMON_SW",
    "VMON_ADC", "IMON_ADC",
):
    ensure(board, name)

if PHASE == "nets":
    for number, name in (("4", "SENSE_EN"), ("5", "SENSE_FAULT_N")):
        set_pad(board, "U1", number, name)
    set_pad(board, "TP10", "1", "VBAT_SENSE_IN")
    set_pad(board, "TP11", "1", "ESC_CURR_IN")
    for track in list(board.GetTracks()):
        if track.GetNetname() in ("VMON_ADC", "IMON_ADC"):
            board.Remove(track)
    pcbnew.SaveBoard(BOARD, board)
    raise SystemExit(0)

if PHASE == "detour":
    pending = []
    for track in list(board.GetTracks()):
        if track.Type() == pcbnew.PCB_VIA_T or track.GetLayer() != B:
            continue
        if track.GetNetname() not in ("NRST", "VDDA"):
            continue
        x1, y1 = mm(track.GetStart().x), mm(track.GetStart().y)
        x2, y2 = mm(track.GetEnd().x), mm(track.GetEnd().y)
        if hits(x1, y1, x2, y2, RESERVED):
            pending.append((track.GetNetname(), x1, y1, x2, y2))
            board.Remove(track)
    south = RESERVED[3] + 0.7
    for name, x1, y1, x2, y2 in pending:
        net = HELD[name]
        add_track(board, net, B, x1, y1, x1, south)
        add_track(board, net, B, x1, south, x2, south)
        add_track(board, net, B, x2, south, x2, y2)
    print("detoured", len(pending))
    pcbnew.SaveBoard(BOARD, board)
    raise SystemExit(0)

parts = [
    ("U20", LIB, "ADI_CP-10-16", "Quad_Libraries:ADI_CP-10-16", "ADG7421FBCPZ-RL7", 99.2, 90.2, 0,
     {"1": "VBAT_PRE", "2": "IMON_PRE", "3": "SENSE_FAULT_N", "4": "GND", "5": "VDD",
      "6": "GND", "7": "SENSE_EN", "8": "SENSE_EN", "9": "IMON_SW", "10": "VMON_SW"}),
    ("D20", f"{KICAD}/Package_TO_SOT_SMD.pretty", "SOT-363_SC-70-6", "Package_TO_SOT_SMD:SOT-363_SC-70-6",
     "BAV199S-QZ", 92.8, 86.2, 0, {"1": "VDD", "3": "IMON_BIAS", "4": "VDD", "6": "VBAT_BIAS"}),
    ("D21", LIB, "Nexperia_SOD882BD", "Quad_Libraries:Nexperia_SOD882BD", "PESD30VL1BLS-QYL",
     94.0, 86.9, 0, {"1": "VBAT_SENSE_IN", "2": "GND"}),
    ("D22", LIB, "Nexperia_SOD882BD", "Quad_Libraries:Nexperia_SOD882BD", "PESD30VL1BLS-QYL",
     90.6, 89.3, 0, {"1": "ESC_CURR_IN", "2": "GND"}),
    ("C45", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 99.2, 93.6, 0, {"1": "VDD", "2": "GND"}),
    ("C46", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 102.4, 86.4, 90, {"1": "VMON_ADC", "2": "GND"}),
    ("C47", f"{KICAD}/Capacitor_SMD.pretty", "C_0603_1608Metric", "Capacitor_SMD:C_0603_1608Metric",
     "100 nF", 102.4, 94.6, 90, {"1": "IMON_ADC", "2": "GND"}),
]
resistors = {
    "R45": (92.8, 82.5, 90, "56k2 0.1%", "VBAT_SENSE_IN", "VBAT_DIV_MID"),
    "R46": (92.8, 85.6, 90, "56k2 0.1%", "VBAT_DIV_MID", "VBAT_PRE"),
    "R47": (92.8, 88.7, 90, "10k 0.1%", "VBAT_PRE", "GND"),
    "R56": (92.8, 91.8, 90, "100k 1%", "SENSE_EN", "GND"),
    "R57": (92.8, 94.9, 90, "10k 1%", "VDD", "SENSE_FAULT_N"),
    "R49": (95.8, 82.5, 90, "15k 0.1%", "ESC_CURR_IN", "IMON_PRE"),
    "R50": (95.8, 85.6, 90, "27k4 0.1%", "IMON_PRE", "GND"),
    "R48": (95.8, 88.7, 90, "100k 1%", "VBAT_BIAS", "VBAT_PRE"),
    "R51": (95.8, 91.8, 90, "100k 1%", "IMON_BIAS", "IMON_PRE"),
    "R58": (95.8, 94.9, 0, "1k 1%", "VDD", "GND"),
    "R52": (102.4, 89.4, 90, "4k7 1%", "VMON_SW", "VMON_ADC"),
    "R53": (102.4, 92.4, 90, "4k7 1%", "IMON_SW", "IMON_ADC"),
    "R54": (105.8, 86.4, 0, "100k 1%", "VMON_ADC", "GND"),
    "R55": (105.8, 94.6, 0, "100k 1%", "IMON_ADC", "GND"),
}
for ref, (x, y, rot, value, a, b) in resistors.items():
    parts.append((ref, f"{KICAD}/Resistor_SMD.pretty", "R_0603_1608Metric", "Resistor_SMD:R_0603_1608Metric",
                  value, x, y, rot, {"1": a, "2": b}))

placed = []
for ref, folder, name, fpid, value, x, y, rot, nets in parts:
    print("place", ref, flush=True)
    placed.append(load_fp(folder, name, fpid, ref, value, x, y, rot, nets, board))
print("escaping", flush=True)
escape(board, board.FindFootprintByReference("U20"))
print("placed", len(placed), flush=True)

# One route of the new nets. Existing copper stays. Each ADG7421F pad already
# has its reserved escape, so the search starts outside the 0.5 mm pitch.
OX, OY, STEP = 88.0, 74.0, 0.1
NX, NY = 250, 280
NEED = 0.16 + 0.075


def cell(x, y):
    return int(round((x - OX) / STEP)), int(round((y - OY) / STEP))


def inside(ix, iy):
    return 0 <= ix < NX and 0 <= iy < NY


def layer_index(layer):
    return 0 if layer == F else 1


blocked = bytearray(2 * NX * NY)


def mark(layer, ix, iy):
    if inside(ix, iy):
        blocked[layer * NX * NY + iy * NX + ix] = 1


def blocked_at(layer, ix, iy):
    return not inside(ix, iy) or blocked[layer * NX * NY + iy * NX + ix]


def stamp_disk(layer, x, y, radius):
    ix, iy = cell(x, y)
    rad = int(math.ceil(radius / STEP)) + 1
    for dx in range(-rad, rad + 1):
        for dy in range(-rad, rad + 1):
            if dx * dx + dy * dy <= (radius / STEP) ** 2:
                mark(layer, ix + dx, iy + dy)


KEEP = 0.16 + 0.075


def build_blocked(skip):
    global blocked
    blocked = bytearray(2 * NX * NY)
    for track in board.GetTracks():
        if track.GetNetname() == skip:
            continue
        if track.Type() == pcbnew.PCB_VIA_T:
            for layer in (0, 1):
                stamp_disk(layer, mm(track.GetPosition().x), mm(track.GetPosition().y), 0.275 + KEEP)
        else:
            x1, y1 = mm(track.GetStart().x), mm(track.GetStart().y)
            x2, y2 = mm(track.GetEnd().x), mm(track.GetEnd().y)
            steps = max(1, int(math.hypot(x2 - x1, y2 - y1) / 0.05))
            width = mm(track.GetWidth()) / 2 + KEEP
            for step in range(steps + 1):
                t = step / steps
                stamp_disk(layer_index(track.GetLayer()), x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            if not pad.GetNumber() or pad.GetNetname() == skip:
                continue
            px, py = mm(pad.GetPosition().x), mm(pad.GetPosition().y)
            radius = max(mm(pad.GetSize().x), mm(pad.GetSize().y)) / 2 + KEEP
            for layer, flag in ((0, F), (1, B)):
                if pad.IsOnLayer(flag):
                    stamp_disk(layer, px, py, radius)


def walkable(layer, ix, iy, own):
    if not inside(ix, iy):
        return False
    if (ix, iy, layer) in own:
        return True
    x, y = OX + ix * STEP, OY + iy * STEP
    if not (88.6 <= x <= 133.4 and 68.6 <= y <= 113.4):
        return False
    return not blocked_at(layer, ix, iy)


def nearest(board, name, x, y):
    best = None
    for track in board.GetTracks():
        if track.GetNetname() != name:
            continue
        if track.Type() == pcbnew.PCB_VIA_T:
            point = (mm(track.GetPosition().x), mm(track.GetPosition().y), 0)
        else:
            point = (mm(track.GetStart().x), mm(track.GetStart().y), layer_index(track.GetLayer()))
        dist = math.hypot(point[0] - x, point[1] - y)
        if best is None or dist < best[0]:
            best = (dist, point)
    return None if best is None else best[1]


def snap_cell(x, y, layer, own):
    ix, iy = cell(x, y)
    if walkable(layer, ix, iy, own):
        return ix, iy, layer
    for radius in range(1, 15):
        for dx in range(-radius, radius + 1):
            for dy in range(-radius, radius + 1):
                if max(abs(dx), abs(dy)) != radius:
                    continue
                if walkable(layer, ix + dx, iy + dy, own):
                    return ix + dx, iy + dy, layer
    return None


def search(start, goal, own):
    import heapq
    snapped = snap_cell(start[0], start[1], start[2], own)
    goal_cell = snap_cell(goal[0], goal[1], goal[2], own)
    if snapped is None or goal_cell is None:
        return None
    sx, sy, sl = snapped
    gx, gy, gl = goal_cell
    queue = [(0, (sx, sy, sl))]
    cost = {(sx, sy, sl): 0}
    prev = {(sx, sy, sl): None}
    while queue:
        spent, node = heapq.heappop(queue)
        if spent != cost[node]:
            continue
        if (node[0], node[1]) == (gx, gy) and node[2] == gl:
            path = []
            while node is not None:
                path.append(node)
                node = prev[node]
            return path[::-1]
        ix, iy, layer = node
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = ix + dx, iy + dy
            if not walkable(layer, nx, ny, own):
                continue
            nxt = (nx, ny, layer)
            price = spent + 1
            if price < cost.get(nxt, 1e18):
                cost[nxt] = price
                prev[nxt] = node
                heapq.heappush(queue, (price, nxt))
        other = (ix, iy, 1 - layer)
        if walkable(0, ix, iy, own) and walkable(1, ix, iy, own) and spent + 8 < cost.get(other, 1e18):
            cost[other] = spent + 8
            prev[other] = node
            heapq.heappush(queue, (spent + 8, other))
    return None


def paint(path, name):
    net = ensure(board, name)
    run = path[0]
    for prev, node in zip(path, path[1:]):
        if node[2] != prev[2]:
            if run != prev:
                add_track(board, net, F if prev[2] == 0 else B,
                          OX + run[0] * STEP, OY + run[1] * STEP,
                          OX + prev[0] * STEP, OY + prev[1] * STEP)
            add_via(board, net, OX + prev[0] * STEP, OY + prev[1] * STEP)
            run = node
            continue
        step = (node[0] - prev[0], node[1] - prev[1])
        old = (prev[0] - run[0], prev[1] - run[1])
        if prev != run and step != old:
            add_track(board, net, F if prev[2] == 0 else B,
                      OX + run[0] * STEP, OY + run[1] * STEP,
                      OX + prev[0] * STEP, OY + prev[1] * STEP)
            run = prev
    last = path[-1]
    if run != last and run[2] == last[2]:
        add_track(board, net, F if last[2] == 0 else B,
                  OX + run[0] * STEP, OY + run[1] * STEP,
                  OX + last[0] * STEP, OY + last[1] * STEP)


own_pads = {}
for footprint in board.GetFootprints():
    for pad in footprint.Pads():
        net_name = pad.GetNetname()
        if not net_name or net_name.startswith("unconnected"):
            continue
        layer = 1 if pad.IsOnLayer(B) and not pad.IsOnLayer(F) else 0
        own_pads.setdefault(net_name, []).append((mm(pad.GetPosition().x), mm(pad.GetPosition().y), layer))

new_nets = [
    "VBAT_SENSE_IN", "VBAT_DIV_MID", "VBAT_PRE", "VBAT_BIAS", "ESC_CURR_IN", "IMON_PRE",
    "IMON_BIAS", "VMON_SW", "IMON_SW", "VMON_ADC", "IMON_ADC", "SENSE_EN", "SENSE_FAULT_N", "VDD", "GND",
]
failed = []
for name in new_nets:
    print("routing", name, flush=True)
    build_blocked(name)
    points = own_pads.get(name, [])
    if len(points) < 2:
        continue
    # GND and VDD already span the board. Tie each new pad to the nearest existing via.
    if name in ("GND", "VDD"):
        targets = []
        for footprint in board.GetFootprints():
            if footprint.GetReference() not in {item[0] for item in parts}:
                continue
            for pad in footprint.Pads():
                if pad.GetNetname() == name:
                    layer = 1 if pad.IsOnLayer(B) and not pad.IsOnLayer(F) else 0
                    targets.append((mm(pad.GetPosition().x), mm(pad.GetPosition().y), layer))
        for point in targets:
            goal = nearest(board, name, point[0], point[1])
            if goal is None or math.hypot(goal[0] - point[0], goal[1] - point[1]) < 0.3:
                continue
            own = {(*cell(point[0], point[1]), point[2]), (*cell(goal[0], goal[1]), goal[2])}
            path = search(point, goal, own)
            if path is None:
                failed.append(name)
            else:
                paint(path, name)
        continue
    pending = points[1:]
    joined = [points[0]]
    while pending:
        dist, src, index = min(
            (math.hypot(a[0] - b[0], a[1] - b[1]), a, i) for a in joined for i, b in enumerate(pending)
        )
        dst = pending[index]
        own = {(*cell(src[0], src[1]), src[2]), (*cell(dst[0], dst[1]), dst[2])}
        path = search(src, dst, own)
        if path is None:
            failed.append(f"{name} {src} -> {dst}")
            pending.pop(index)
            continue
        paint(path, name)
        joined.append(pending.pop(index))

pcbnew.SaveBoard(BOARD, board)
print("failed", len(failed))
for item in failed:
    print(" ", item)
