"""BC46 gate stack_fit: BC46-FC stacked on BC46-ESC (study/SPLIT.md, plan Phase 5).

    <KiCad python> tools/kpy.py loop/check_stack.py [--fc FC.kicad_pcb] [--esc ESC.kicad_pcb] [--gap 10.0] [--json out]
    <KiCad python> tools/kpy.py loop/check_stack.py --selftest [--fc ...] [--esc ...]   # J4 mouth direction test

Stack: ESC below, its top face (F) up; FC above, its bottom face (B) down, the same x / y (no mirror: both boards
are drawn from the top). z = 0 is the ESC top surface, z = GAP the FC bottom surface. GAP is the standoff length,
board to board; a soft-mount grommet flange between a board and the standoff only adds to it, so it is ignored.

Checks (exit 0 = all PASS):
  outline       both board outlines the same, to 0.05 mm
  holes         4 M3 holes on each board, the same spots to 0.05 mm, a 30.5 mm square, the same drill
  standoff      no facing-side body (or mated plug, cable, wire) inside the standoff's corner radius
  heights       every facing-side body has a known height (STEP model z, or the TABLE below; unknown is a FAIL)
  gap           every FC-bottom body over an ESC-top body (plan overlap) has CLEAR_MIN between them
  j4_cable      J4 to J4 with an 8-pin JST-SH 1.0 cable: both legs have a free channel, the loop fits where it
                lies over a board, the length needed (bend included) is printed, and each J4's mouth direction
                agrees with its STEP model (the mouth is on the MP-tab side: corrected 23 Dec 2026)
  ufl           over a U.FL (FC top, +UFL_OVER): nothing taller than the receptacle; under it (+UFL_UNDER): the
                stack keeps CLEAR_MIN + UFL_FLEX free between FC-bottom and ESC-top bodies
A body's plan outline is its courtyard (footprint data; larger than the part, so conservative), else its pads.
A body's height is the larger of the STEP model's z extent and the TABLE value, where both exist.
"""
import json
import math
import os
import re
import sys

import pcbnew

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
T = pcbnew.ToMM

# --- assumptions (printed with the result) -----------------------------------------------------------------
GAP_DEFAULT = 10.0     # 10 mm M3 standoffs: owner, 23 Dec 2026 (was 5.0, assumed). ASSUME nylon hex, 5.5 mm across flats
STANDOFF_R = 6.35 / 2  # its corner radius (5.5 mm across flats = 6.35 across corners)
STANDARD_GAPS = (5.0, 6.0, 7.0, 8.0, 10.0)   # common M3 nylon standoff lengths, reported for the owner
BOARD_L = 46.1
CLEAR_MIN = round(2 * 0.0075 * BOARD_L, 2)  # IPC-6012 bow and twist 0.75 % (SMT boards), both boards toward each other
HOLE_TOL = 0.05
HOLE_PITCH = 30.5
# JST SH 1.0 cable (8-pin, SHR-08V-S housings)
WIRE_OD = 0.8          # ASSUME the upper end of the SH insulation O.D. range (AWG 28); not re-read today
BEND_R_MIN = 3 * WIRE_OD   # ASSUME 3 x O.D., stricter than the usual IPC/WHMA-A-620 figure for unshielded wire
LEAD = 2 * WIRE_OD     # ASSUME straight run out of the housing before the bend starts
PLUG_OUT = 2.0         # ASSUME the mated SHR housing stands 2.0 mm out of the header face (measure a mated pair)
# wires soldered to bare pads on a facing side: they lie flat and leave over the nearest board edge
SOLDER = 0.3
WIRE_PADS = {"Pad_3x4mm": (2.9, "battery lead, ASSUME 14 AWG silicone, O.D. 2.9 mm", True),
             "Pad_1.6x2.4mm": (1.3, "motor lead, ASSUME 22 AWG silicone, O.D. 1.3 mm", True),
             "Pad_1x1mm": (0.6, "signal wire, ASSUME 30 AWG, O.D. 0.6 mm (pad + 0.5 mm only)", False)}
UFL_OVER = 2.0         # ASSUME the mated U.FL-LP plug and the U.FL-LP-N-2 tool need 2.0 mm round the receptacle
UFL_UNDER = 1.0        # ASSUME the area under it, receptacle courtyard + 1.0 mm
UFL_FLEX = CLEAR_MIN   # ASSUME under it, on top of CLEAR_MIN, the FC may be pushed down this far while mating

# Heights (mm, max seated height) for the parts on these boards. Where a KiCad STEP model exists the larger
# value is used. ENVELOPE = datasheet not read on 21 Dec 2026, a value at or above the part's class.
TABLE = {
    "C_1206_3216Metric": (1.80, "Samsung CL31A106KBHNNNE / CL31A226KAHNNNE, thickness code H = 1.60 +-0.20"),
    "C_0805_2012Metric": (1.45, "Samsung CL21A106KAYNNNE, 1.25 +-0.20"),
    "C_0603_1608Metric": (0.90, "Samsung CL10A106KP8NNNC, thickness code 8 = 0.80 +-0.10"),
    "L_Sunlord_MWSA0402S": (2.00, "ENVELOPE Sunlord MWSA0402S-3R3MT (KiCad model 1.80)"),
    "L_0805_2012Metric": (1.25, "TDK MLZ2012 series, 1.25 max"),
    "R_2512_6332Metric": (1.50, "ENVELOPE HoLRS2512-3W-0.25mR alloy shunt (KiCad's 0.60 model is thick film)"),
    "SOT-723": (0.55, "JEDEC SOT-723, 0.50 +-0.05"),
    "TI_SO-PowerPAD-8_ThermalVias": (1.70, "TI DDA0008B (HSOIC-8 PowerPAD) outline, 1.70 max"),
    "LED_SK6812_EC15_1.5x1.5mm": (1.00, "ENVELOPE OPSCO SK6805-EC15, 1.5 x 1.5 mm body"),
    "D_SMB": (2.44, "JEDEC DO-214AA (SMB), 2.44 max"),
    "D_SOD-323": (1.10, "SOD-323, 1.10 max"),
    "SOT-23-6": (1.45, "SOT-23-6, 1.45 max"),
    "SOT-363_SC-70-6": (1.10, "SC-70-6, 1.10 max"),
    "Vishay_PowerPAIR-3x3_SiZ340DT": (0.80, "Vishay SiZ340DT, PowerPAIR 3 x 3, 0.80 max"),
    "USB_C_Receptacle_HRO_TYPE-C-31-M-12": (3.50, "ENVELOPE HRO TYPE-C-31-M-12 mid-mount-free SMT receptacle"),
    "JST_SH_SM08B-SRSS-TB_1x08-1MP_P1.00mm_Horizontal": (2.95, "JST SH side entry, 2.95 (KiCad model 2.96)"),
    "U.FL_Hirose_U.FL-R-SMT-1_Vertical": (1.25, "Hirose U.FL-R-SMT-1, 1.25 (KiCad model 1.25)"),
    "QFN-48-1EP_7x7mm_P0.5mm_EP5.6x5.6mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-40-1EP_6x6mm_P0.5mm_EP4.6x4.6mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-32-1EP_5x5mm_P0.5mm_EP3.7x3.7mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-32-1EP_5x5mm_P0.5mm_EP3.3x3.3mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-24-1EP_4x4mm_P0.5mm_EP2.6x2.6mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-24-1EP_4x4mm_P0.5mm_EP2.65x2.65mm": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_Vias0.3": (1.00, "JEDEC MO-220 VQFN, 1.00 max"),
    "HTSSOP-28-1EP_4.4x9.7mm_P0.65mm_EP2.75x6.2mm": (1.20, "JEDEC MO-153 HTSSOP, 1.20 max"),
    "WSON-8-1EP_6x5mm_P1.27mm_EP3.4x4.3mm": (0.80, "Winbond WSON-8 6 x 5, 0.80 max"),
    "Bosch_LGA-14_3x2.5mm_P0.5mm": (1.00, "ENVELOPE Bosch BMI270 LGA-14"),
    "Bosch_LGA-10_2x2mm_P0.5mm_BMP581": (1.00, "ENVELOPE Bosch BMP581 LGA-10"),
    "Texas_X2SON-4_1x1mm_P0.65mm_NoEP": (0.40, "TI X2SON-4, 0.40 max"),
    "YXC_TCXO_2016": (1.00, "ENVELOPE YXC 2016 TCXO"),
    "Walsin_BPF_1608_3pad": (1.00, "ENVELOPE Walsin 1608 band-pass filter"),
    "MountingHole_3.2mm_M3": (0.0, "no part (the standoff is checked on its own)"),
    "Fiducial_1mm_Mask2mm": (0.0, "bare copper fiducial, no part"),
}
for _k, (_od, _why, _edge) in WIRE_PADS.items():
    TABLE[_k] = (round(_od + SOLDER, 2), _why + " + %.1f solder" % SOLDER)

MODEL_DIRS = [os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/3dmodels"),
              "/Applications/KiCad.app/Contents/SharedSupport/3dmodels"]
_PT = re.compile(r"CARTESIAN_POINT\s*\(\s*'[^']*'\s*,\s*\(\s*([-\d.Ee+]+)\s*,\s*([-\d.Ee+]+)\s*,\s*([-\d.Ee+]+)\s*\)")
_step_cache = {}


def step_extent(fname):
    """(xmin, xmax, ymin, ymax, zmin, zmax) of a STEP file's points, or None. KiCad library models are one
    solid in model coordinates (mm, z = 0 on the board), so the points' box is the body's box."""
    path = fname
    for var in ("${KICAD10_3DMODEL_DIR}", "${KICAD9_3DMODEL_DIR}", "${KICAD8_3DMODEL_DIR}", "${KICAD_3DMODEL_DIR}"):
        if path.startswith(var):
            rest = path[len(var):].lstrip("/")
            path = next((os.path.join(d, rest) for d in MODEL_DIRS if os.path.exists(os.path.join(d, rest))), path)
    if path.endswith(".wrl"):
        path = path[:-4] + ".step"
    if path in _step_cache:
        return _step_cache[path]
    ext = None
    if os.path.exists(path):
        txt = open(path, errors="ignore").read()
        pts = [tuple(map(float, m.groups())) for m in _PT.finditer(txt)]
        if pts and "MILLI" in txt:
            xs, ys, zs = zip(*pts)
            ext = (min(xs), max(xs), min(ys), max(ys), min(zs), max(zs))
    _step_cache[path] = ext
    return ext


def rect_of(fp):
    side = pcbnew.B_CrtYd if fp.IsFlipped() else pcbnew.F_CrtYd
    cy = fp.GetCourtyard(side)
    if cy.OutlineCount():
        bb = cy.BBox()
        return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())), "courtyard"
    pads = list(fp.Pads())
    if pads:
        boxes = [p.GetBoundingBox() for p in pads]
        return (min(T(b.GetLeft()) for b in boxes), min(T(b.GetTop()) for b in boxes),
                max(T(b.GetRight()) for b in boxes), max(T(b.GetBottom()) for b in boxes)), "pads"
    bb = fp.GetBoundingBox(False)
    return (T(bb.GetLeft()), T(bb.GetTop()), T(bb.GetRight()), T(bb.GetBottom())), "bbox"


def height_of(fp):
    name = str(fp.GetFPID().GetLibItemName())
    srcs = []
    for m in fp.Models():
        if not m.m_Show:
            continue
        ext = step_extent(m.m_Filename)
        if ext is None:
            continue
        rx, ry = abs(m.m_Rotation.x) % 360, abs(m.m_Rotation.y) % 360
        if rx or ry:   # tipped model: take its largest extent as the height (conservative)
            h = max(ext[1] - ext[0], ext[3] - ext[2], ext[5] - ext[4]) * max(m.m_Scale.x, m.m_Scale.y, m.m_Scale.z)
        else:
            h = ext[5] * m.m_Scale.z + m.m_Offset.z
        srcs.append(("step", round(h, 2), os.path.basename(m.m_Filename)))
    if name in TABLE:
        srcs.append(("table", TABLE[name][0], TABLE[name][1]))
    if not srcs:
        return None, []
    return max(s[1] for s in srcs), srcs


def overlap(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def grow(r, d):
    return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)


def load(path, tag):
    b = pcbnew.LoadBoard(path)
    eb = b.GetBoardEdgesBoundingBox()
    edge = (T(eb.GetLeft()), T(eb.GetTop()), T(eb.GetRight()), T(eb.GetBottom()))
    parts, holes, fps = [], [], {}
    for fp in b.GetFootprints():
        ref, name = fp.GetReference(), str(fp.GetFPID().GetLibItemName())
        fps[ref] = fp
        side = "B" if fp.IsFlipped() else "F"
        for p in fp.Pads():
            if p.GetDrillSize().x >= pcbnew.FromMM(3.0):
                holes.append((ref, T(p.GetPosition().x), T(p.GetPosition().y), T(p.GetDrillSize().x)))
        rect, rsrc = rect_of(fp)
        h, srcs = height_of(fp)
        if name in WIRE_PADS and WIRE_PADS[name][2]:      # the wire runs off over the nearest board edge
            d = {"L": rect[0] - edge[0], "T": rect[1] - edge[1], "R": edge[2] - rect[2], "B": edge[3] - rect[3]}
            e = min(d, key=d.get)
            rect = (edge[0] if e == "L" else rect[0], edge[1] if e == "T" else rect[1],
                    edge[2] if e == "R" else rect[2], edge[3] if e == "B" else rect[3])
            rsrc = "pad + wire to edge " + e
        elif name in WIRE_PADS:
            rect = grow(rect, 0.5)
        parts.append({"board": tag, "ref": ref, "fp": name, "side": side, "rect": rect, "rect_src": rsrc,
                      "h": h, "h_src": srcs, "value": fp.GetValue()})
    return {"path": path, "edge": edge, "parts": parts, "holes": holes, "fps": fps,
            "thick": T(b.GetDesignSettings().GetBoardThickness())}


def step_mouth(fname):
    """Mouth direction of a side-entry header from its STEP model alone, in model coordinates (pin row along x).
    The solder tails are the thin metal that reaches past the housing at board level (z < 0.25 mm) on one side of
    the depth axis (y); the mouth is the opposite face. Returns (0, -1) or (0, +1), or None if it cannot tell."""
    path = fname
    for var in ("${KICAD10_3DMODEL_DIR}", "${KICAD9_3DMODEL_DIR}", "${KICAD8_3DMODEL_DIR}", "${KICAD_3DMODEL_DIR}"):
        if path.startswith(var):
            rest = path[len(var):].lstrip("/")
            path = next((os.path.join(d, rest) for d in MODEL_DIRS if os.path.exists(os.path.join(d, rest))), path)
    if not os.path.exists(path):
        return None
    pts = [tuple(map(float, m.groups())) for m in _PT.finditer(open(path, errors="ignore").read())]
    zmax = max(p[2] for p in pts)
    mid = [p[1] for p in pts if 0.35 * zmax <= p[2] <= 0.7 * zmax]
    low = [p[1] for p in pts if p[2] < 0.25]
    if not mid or not low:
        return None
    past_pos, past_neg = max(low) - max(mid), min(mid) - min(low)
    if abs(past_pos - past_neg) < 0.2:
        return None
    return (0.0, -1.0) if past_pos > past_neg else (0.0, 1.0)     # tails on +y -> mouth on -y, and vice versa


def _to_board(fp, lx, ly):
    """Footprint-local vector (KiCad's local frame, as GetFPRelativePosition gives it) to board axes."""
    a = math.radians(fp.GetOrientationDegrees())
    return (lx * math.cos(a) + ly * math.sin(a), -lx * math.sin(a) + ly * math.cos(a))


def j4_geom(board, tag):
    """J4 header: mouth direction u, pin positions, body box from the STEP model, and the row centre.
    u comes from the pads: on the SM08B-SRSS-TB the mouth is on the MP-tab side and the solder tails at the back
    (corrected 23 Dec 2026; the first version had it reversed). Self-test: u must agree with the mouth found in the
    STEP model itself (step_mouth); a disagreement is a FAIL, so the rule cannot flip again unnoticed."""
    fp = board["fps"]["J4"]
    sig = [(p.GetNumber(), T(p.GetPosition().x), T(p.GetPosition().y)) for p in fp.Pads() if p.GetNumber() != "MP"]
    mp = [(T(p.GetPosition().x), T(p.GetPosition().y)) for p in fp.Pads() if p.GetNumber() == "MP"]
    sx, sy = sum(s[1] for s in sig) / len(sig), sum(s[2] for s in sig) / len(sig)
    mx, my = sum(m[0] for m in mp) / len(mp), sum(m[1] for m in mp) / len(mp)
    ux, uy = mx - sx, my - sy                     # signal row (back) -> MP tabs (mouth)
    n = math.hypot(ux, uy)
    u = (round(ux / n, 6), round(uy / n, 6))
    model = fp.Models()[0]
    ext = step_extent(model.m_Filename)
    # model frame -> footprint local: y is negated (STEP y up); a bottom-side footprint mirrors local y again
    def local(X, Y):
        lx, ly = X, -Y
        if fp.IsFlipped():
            ly = -ly
        if model.m_Rotation.z:
            r = math.radians(model.m_Rotation.z)
            lx, ly = lx * math.cos(r) + ly * math.sin(r), -lx * math.sin(r) + ly * math.cos(r)
        return lx, ly
    ox, oy = T(fp.GetPosition().x), T(fp.GetPosition().y)
    corners = []
    for X in (ext[0], ext[1]):
        for Y in (ext[2], ext[3]):
            dx, dy = _to_board(fp, *local(X + model.m_Offset.x, Y + model.m_Offset.y))
            corners.append((ox + dx, oy + dy))
    body = (min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners))
    sm = step_mouth(model.m_Filename)
    if sm is None:
        selftest = (False, "STEP model gives no mouth direction")
    else:
        v = _to_board(fp, *local(*sm))
        dot = v[0] * u[0] + v[1] * u[1]
        selftest = (dot > 0.9, "pads give mouth %s, STEP model gives %s (dot %.2f)" % (u, (round(v[0], 3), round(v[1], 3)), dot))
    part = next(p for p in board["parts"] if p["ref"] == "J4")
    return {"tag": tag, "u": u, "pins": {s[0]: (s[1], s[2]) for s in sig}, "row": (sx, sy), "body": body,
            "h": part["h"], "pos": (ox, oy), "selftest": selftest}


def along(u, pt):
    return u[0] * pt[0] + u[1] * pt[1]


def strip(u, s0, s1, c, half):
    """Plan box of the strip from s0 to s1 along u (axis-parallel u only), centred on c across it."""
    if abs(u[1]) < 1e-6:
        xs = sorted((s0 * u[0], s1 * u[0]))
        return (xs[0], c[1] - half, xs[1], c[1] + half)
    ys = sorted((s0 * u[1], s1 * u[1]))
    return (c[0] - half, ys[0], c[0] + half, ys[1])


def stack_bodies(fc, esc, gap, jf, je):
    """All bodies in the gap with z ranges: ESC top parts [0, h], FC bottom parts [gap - h, gap], the two mated
    plugs, and the two cable legs (plug back to the loop start, at the wire exit height)."""
    bodies = []
    for p in esc["parts"]:
        if p["side"] == "F" and p["h"]:
            bodies.append(dict(p, z=(0.0, p["h"]), face="esc_top"))
    for p in fc["parts"]:
        if p["side"] == "B" and p["h"]:
            bodies.append(dict(p, z=(gap - p["h"], gap), face="fc_bot"))
    u = je["u"]
    legs = {}
    face = {}
    for g, b in ((je, "esc"), (jf, "fc")):
        s_face = max(along(u, (g["body"][0], g["body"][1])), along(u, (g["body"][2], g["body"][3])),
                     along(u, (g["body"][0], g["body"][3])), along(u, (g["body"][2], g["body"][1])))
        face[b] = s_face
        width = (g["body"][2] - g["body"][0]) if abs(u[0]) < 1e-6 else (g["body"][3] - g["body"][1])
        zr = (0.0, g["h"]) if b == "esc" else (gap - g["h"], gap)
        bodies.append({"board": b, "ref": "J4 plug", "fp": "SHR-08V-S (mated, ASSUME)", "side": "virtual",
                       "rect": strip(u, s_face, s_face + PLUG_OUT, g["pos"], width / 2), "rect_src": "J4 body width",
                       "h": g["h"], "h_src": [("assume", g["h"], "housing no taller than the header")],
                       "z": zr, "face": "esc_top" if b == "esc" else "fc_bot", "value": ""})
    exit_s = {b: face[b] + PLUG_OUT for b in face}
    s_loop = max(exit_s.values()) + LEAD
    pin_span = max(along((u[1], -u[0]), p) for p in je["pins"].values()) - \
        min(along((u[1], -u[0]), p) for p in je["pins"].values())
    half = (pin_span + WIRE_OD) / 2
    zc = {"esc": je["h"] / 2, "fc": gap - jf["h"] / 2}
    for g, b in ((je, "esc"), (jf, "fc")):
        legs[b] = {"board": b, "ref": "SH cable leg", "fp": "8 x %.1f mm wire" % WIRE_OD, "side": "virtual",
                   "rect": strip(u, exit_s[b], s_loop, g["row"], half), "rect_src": "plug back to loop start",
                   "h": WIRE_OD, "h_src": [("assume", WIRE_OD, "flat lay")],
                   "z": (zc[b] - WIRE_OD / 2, zc[b] + WIRE_OD / 2), "face": "esc_top" if b == "esc" else "fc_bot",
                   "value": ""}
    # the loop (see cable_length): its plan strip from the loop start outward, and its height span
    d = zc["fc"] - zc["esc"]
    r = max(d / 2, BEND_R_MIN)
    reach = math.sqrt(max(0.0, (2 * r) ** 2 - (d / 2 + r) ** 2)) + r
    zm = (zc["fc"] + zc["esc"]) / 2
    zspan = (zm - r - WIRE_OD / 2, zm + r + WIRE_OD / 2) if d < 2 * r else (zc["esc"] - WIRE_OD / 2, zc["fc"] + WIRE_OD / 2)
    loop = {"board": "both", "ref": "SH cable loop", "fp": "bend r %.2f" % r, "side": "virtual",
            "rect": strip(u, s_loop, s_loop + reach, je["row"], half), "rect_src": "loop start to its far end",
            "h": zspan[1] - zspan[0], "h_src": [("model", round(zspan[1] - zspan[0], 2), "loop height")],
            "z": zspan, "face": "loop", "value": ""}
    return bodies, legs, {"exit_s": exit_s, "s_loop": s_loop, "zc": zc, "u": u, "half": half, "loop": loop,
                          "reach": reach}


def check_loop(bodies, geo, gap, edge):
    """Where the loop lies over a board (the mouths face inward, or the loop falls short of the edge), the free
    height there must hold a 180 degree turn at the minimum bend radius, wherever it sits: 2 BEND_R_MIN + WIRE_OD,
    plus CLEAR_MIN to the ESC-top bodies under it and to the FC-bottom bodies over it. Past the board edge it is
    free (the frame is not checked)."""
    lp = geo["loop"]
    r = lp["rect"]
    inside = (max(r[0], edge[0]), max(r[1], edge[1]), min(r[2], edge[2]), min(r[3], edge[3]))
    if inside[0] >= inside[2] or inside[1] >= inside[3]:
        return [], ["loop lies wholly past the board edge: no board body under or over it"]
    under = [b for b in bodies if b["face"] == "esc_top" and overlap(b["rect"], inside)]
    over = [b for b in bodies if b["face"] == "fc_bot" and overlap(b["rect"], inside)]
    fb = max(under, key=lambda b: b["z"][1], default=None)
    cb = min(over, key=lambda b: b["z"][0], default=None)
    floor = fb["z"][1] if fb else 0.0
    ceil = cb["z"][0] if cb else gap
    need = 2 * BEND_R_MIN + WIRE_OD + 2 * CLEAR_MIN
    ev = ["loop over the boards at %s: free height %.2f mm between %s (top z %.2f) and %s (bottom z %.2f); "
          "a turn at r %.1f needs %.2f + 2 x %.2f = %.2f"
          % (tuple(round(x, 2) for x in inside), ceil - floor, name(fb) if fb else "the ESC surface", floor,
             name(cb) if cb else "the FC surface", ceil, BEND_R_MIN, 2 * BEND_R_MIN + WIRE_OD, CLEAR_MIN, need)]
    fails = []
    if ceil - floor < need:
        fails.append("cable loop over the boards has %.2f mm free height, needs %.2f" % (ceil - floor, need))
    return fails, ev


def name(b):
    return "%s %s %s" % (b["board"].upper(), b["ref"], b["fp"])


def check_gap(bodies, gap):
    fails, worst = [], []
    esc_top = [b for b in bodies if b["face"] == "esc_top"]
    fc_bot = [b for b in bodies if b["face"] == "fc_bot"]
    for a in fc_bot:
        for c in esc_top:
            if not overlap(a["rect"], c["rect"]):
                continue
            clear = a["z"][0] - c["z"][1]
            worst.append((clear, a, c))
            if clear < CLEAR_MIN:
                fails.append("%s (z %.2f..%.2f) over %s (z %.2f..%.2f): clearance %.2f < %.2f mm"
                             % (name(a), a["z"][0], a["z"][1], name(c), c["z"][0], c["z"][1], clear, CLEAR_MIN))
    worst.sort(key=lambda w: w[0])
    return fails, worst


def check_legs(bodies, legs, gap, geo_u):
    """Each cable leg needs a free channel of WIRE_OD + CLEAR_MIN at every slice along it, between the highest
    ESC-side body under it and the lowest FC-side body over it (the other leg counts as a body; its own J4 and
    plug do not)."""
    fails, ev = [], []
    for b, leg in legs.items():
        r = leg["rect"]
        others = [x for x in bodies if overlap(x["rect"], r) and not (x["board"] == b and x["ref"].startswith("J4"))]
        others += [l for k, l in legs.items() if k != b and overlap(l["rect"], r)]
        along_x = abs(geo_u[1]) < 1e-6
        lo, hi = (r[0], r[2]) if along_x else (r[1], r[3])
        n = max(2, int((hi - lo) / 0.05))
        worst = None
        for i in range(n + 1):
            x = lo + (hi - lo) * i / n
            sl = (x - 0.001, r[1], x + 0.001, r[3]) if along_x else (r[0], x - 0.001, r[2], x + 0.001)
            floor = max([o["z"][1] for o in others if o["face"] == "esc_top" and overlap(o["rect"], sl)] + [0.0])
            ceil = min([o["z"][0] for o in others if o["face"] == "fc_bot" and overlap(o["rect"], sl)] + [gap])
            win = ceil - floor
            if worst is None or win < worst[0]:
                blockers = [o for o in others if overlap(o["rect"], sl)]
                worst = (win, x, floor, ceil, blockers)
        need = WIRE_OD + CLEAR_MIN
        ev.append("%s leg %.2f..%.2f: narrowest channel %.2f mm at %.2f (floor %.2f, ceiling %.2f; %s), needs %.2f"
                  % (b.upper(), lo, hi, worst[0], worst[1], worst[2], worst[3],
                     ", ".join(name(o) for o in worst[4]) or "nothing", need))
        if worst[0] < need:
            fails.append("%s cable leg has %.2f mm at %.2f, needs %.2f (wire %.1f + %.2f)"
                         % (b.upper(), worst[0], worst[1], need, WIRE_OD, CLEAR_MIN))
    return fails, ev


def cable_length(geo, gap, jf, je, edge):
    """Both entries face the same way, so the cable leaves both plugs outward and closes in a loop of bend
    radius r >= BEND_R_MIN. The legs are d apart in z. If d >= 2 r it is a U-bend (pi d / 2). Otherwise it is a
    teardrop: each leg bends away by alpha, then one arc of 180 + 2 alpha, all at radius r, with
    cos(alpha) = (d / 2 + r) / (2 r); its length is r (pi + 4 alpha)."""
    d = geo["zc"]["fc"] - geo["zc"]["esc"]
    r = max(d / 2, BEND_R_MIN)
    alpha = math.acos(min(1.0, (d / 2 + r) / (2 * r)))
    loop = r * (math.pi + 4 * alpha)
    reach = math.sqrt(max(0.0, (2 * r) ** 2 - (d / 2 + r) ** 2)) + r      # loop extent beyond its start
    legs = {b: geo["s_loop"] - geo["exit_s"][b] for b in geo["exit_s"]}
    total = loop + sum(legs.values())
    u = geo["u"]
    s_edge = max(along(u, (edge[0], edge[1])), along(u, (edge[2], edge[3])),
                 along(u, (edge[0], edge[3])), along(u, (edge[2], edge[1])))
    return {"d_mm": round(d, 2), "bend_r_mm": round(r, 2), "alpha_deg": round(math.degrees(alpha), 1),
            "loop_mm": round(loop, 2), "leg_esc_mm": round(legs["esc"], 2), "leg_fc_mm": round(legs["fc"], 2),
            "length_mm": round(total, 1), "loop_past_edge_mm": round(geo["s_loop"] + reach - s_edge, 2),
            "loop_start_inside_edge_mm": round(s_edge - geo["s_loop"], 2)}


def check_ufl(fc, esc, gap, bodies):
    fails, ev = [], []
    for p in fc["parts"]:
        if "U.FL" not in p["fp"]:
            continue
        h_ufl = p["h"]
        over = grow(p["rect"], UFL_OVER)
        under = grow(p["rect"], UFL_UNDER)
        same = [q for q in fc["parts"] if q["side"] == p["side"] and q["ref"] != p["ref"] and q["h"]
                and overlap(q["rect"], over)]
        tall_over = [q for q in same if q["h"] > h_ufl]
        below = [b for b in bodies if overlap(b["rect"], under)]
        ceil_b = min([b for b in below if b["face"] == "fc_bot"], key=lambda b: b["z"][0], default=None)
        floor_b = max([b for b in below if b["face"] == "esc_top"], key=lambda b: b["z"][1], default=None)
        ceil = ceil_b["z"][0] if ceil_b else gap
        floor = floor_b["z"][1] if floor_b else 0.0
        need = CLEAR_MIN + UFL_FLEX
        ev.append("FC %s (%s, %s side, %.2f mm): over zone +%.1f mm: %d parts, tallest %s; under zone +%.1f mm: "
                  "FC side lowest %s, ESC side highest %s: %.2f mm free, needs %.2f"
                  % (p["ref"], p["value"], p["side"], h_ufl, UFL_OVER, len(same),
                     "%s %.2f" % (max(same, key=lambda q: q["h"])["ref"], max(q["h"] for q in same)) if same else "-",
                     UFL_UNDER, "%s z %.2f" % (name(ceil_b), ceil) if ceil_b else "board z %.2f" % gap,
                     "%s z %.2f" % (name(floor_b), floor) if floor_b else "board z 0", ceil - floor, need))
        for q in tall_over:
            fails.append("FC %s %.2f mm over the U.FL zone of %s (receptacle %.2f)" % (q["ref"], q["h"], p["ref"], h_ufl))
        if ceil - floor < need:
            fails.append("under U.FL %s: %.2f mm free between %s and %s, needs %.2f"
                         % (p["ref"], ceil - floor, name(ceil_b) if ceil_b else "the FC", name(floor_b) if floor_b
                            else "the ESC", need))
    return fails, ev


def check_standoff(fc, esc, bodies):
    fails, near = [], []
    for (ref, x, y, dr) in fc["holes"]:
        for b in bodies:
            r = b["rect"]
            dx = max(r[0] - x, 0, x - r[2])
            dy = max(r[1] - y, 0, y - r[3])
            dist = math.hypot(dx, dy)
            near.append((dist, ref, b))
            if dist < STANDOFF_R:
                fails.append("%s is %.2f mm from hole %s centre, standoff corner radius %.2f" % (name(b), dist, ref, STANDOFF_R))
    near.sort(key=lambda n: n[0])
    return fails, near[:3]


def run(fc_path, esc_path, gap):
    fc, esc = load(fc_path, "fc"), load(esc_path, "esc")
    res = {"fc": fc_path, "esc": esc_path, "gap_mm": gap, "checks": {}, "assume": {
        "standoff": "M3 nylon hex, %.1f mm long, 5.5 mm across flats (corner radius %.2f)" % (gap, STANDOFF_R),
        "clear_min_mm": CLEAR_MIN, "clear_min_why": "IPC-6012 bow/twist 0.75 %% x %.1f mm, both boards" % BOARD_L,
        "wire_od_mm": WIRE_OD, "bend_r_min_mm": BEND_R_MIN, "lead_mm": LEAD, "plug_out_mm": PLUG_OUT,
        "ufl_over_mm": UFL_OVER, "ufl_under_mm": UFL_UNDER, "ufl_flex_mm": UFL_FLEX}}
    chk = res["checks"]
    # outline
    d = max(abs(a - b) for a, b in zip(fc["edge"], esc["edge"]))
    chk["outline"] = {"fail": [] if d <= HOLE_TOL else ["outlines differ by %.3f mm" % d],
                      "ev": ["FC %s, ESC %s, thickness %.2f / %.2f" % (fc["edge"], esc["edge"], fc["thick"], esc["thick"])]}
    # holes
    f, ev = [], []
    for b in (fc, esc):
        if len(b["holes"]) != 4:
            f.append("%s has %d M3 holes" % (b["path"], len(b["holes"])))
    for (ref, x, y, dr) in fc["holes"]:
        m = min(esc["holes"], key=lambda h: math.hypot(h[1] - x, h[2] - y)) if esc["holes"] else None
        if m is None:
            continue
        dd = math.hypot(m[1] - x, m[2] - y)
        ev.append("FC %s (%.3f, %.3f) d%.2f  ESC %s (%.3f, %.3f) d%.2f  offset %.3f" % (ref, x, y, dr, m[0], m[1], m[2], m[3], dd))
        if dd > HOLE_TOL:
            f.append("FC %s and ESC %s are %.3f mm apart (tol %.2f)" % (ref, m[0], dd, HOLE_TOL))
        if abs(m[3] - dr) > 0.01:
            f.append("drill FC %s %.2f vs ESC %s %.2f" % (ref, dr, m[0], m[3]))
    for b in (fc, esc):
        xs = sorted({round(h[1], 2) for h in b["holes"]})
        ys = sorted({round(h[2], 2) for h in b["holes"]})
        if len(xs) == 2 and len(ys) == 2:
            ev.append("%s pitch x %.3f y %.3f" % (b["path"].split("/")[-3], xs[1] - xs[0], ys[1] - ys[0]))
            if abs(xs[1] - xs[0] - HOLE_PITCH) > HOLE_TOL or abs(ys[1] - ys[0] - HOLE_PITCH) > HOLE_TOL:
                f.append("%s hole pitch %.3f x %.3f, not %.1f" % (b["path"], xs[1] - xs[0], ys[1] - ys[0], HOLE_PITCH))
        else:
            f.append("%s holes are not a square" % b["path"])
    chk["holes"] = {"fail": f, "ev": ev}
    # heights known
    f, ev = [], []
    for b, side in ((fc, "B"), (esc, "F")):
        facing = [p for p in b["parts"] if p["side"] == side]
        for p in facing:
            if p["h"] is None:
                f.append("%s %s (%s) on a facing side has no height (no STEP model, not in TABLE)" % (b["path"], p["ref"], p["fp"]))
            srcs = {s[0]: s[1] for s in p["h_src"]}
            if "step" in srcs and "table" in srcs and abs(srcs["step"] - srcs["table"]) > 0.3:
                ev.append("check: %s %s STEP %.2f vs table %.2f (larger used)" % (b["path"].split("/")[-3], p["ref"], srcs["step"], srcs["table"]))
        top = sorted([p for p in facing if p["h"] is not None], key=lambda p: -p["h"])[:8]
        ev.append("tallest on %s %s face:" % (b["path"].split("/")[-3], "bottom" if side == "B" else "top"))
        for p in top:
            ev.append("    %-5s %5.2f mm  %-45s %s" % (p["ref"], p["h"], p["fp"][:45],
                      "; ".join("%s %.2f %s" % s for s in p["h_src"])[:120]))
    chk["heights"] = {"fail": f, "ev": ev}
    # J4 geometry
    jf, je = j4_geom(fc, "fc"), j4_geom(esc, "esc")
    f, ev = [], []
    off = math.hypot(jf["pos"][0] - je["pos"][0], jf["pos"][1] - je["pos"][1])
    ev.append("FC J4 at (%.2f, %.2f) bottom, ESC J4 at (%.2f, %.2f) top: %.2f mm apart in plane; entry FC %s, ESC %s"
              % (jf["pos"] + je["pos"] + (off, jf["u"], je["u"])))
    if jf["u"] != je["u"]:
        f.append("J4 entries do not face the same way (FC %s, ESC %s): this cable model does not apply" % (jf["u"], je["u"]))
        chk["j4_cable"] = {"fail": f, "ev": ev}
        bodies, legs, geo = [], {}, None
    else:
        bodies, legs, geo = stack_bodies(fc, esc, gap, jf, je)
    # gap
    if geo:
        g_f, worst = check_gap(bodies, gap)
        ev_g = ["closest facing pairs (plan overlap):"] + ["    %.2f mm  %s z %.2f..%.2f  over  %s z %.2f..%.2f"
                                                          % (w[0], name(w[1]), w[1]["z"][0], w[1]["z"][1], name(w[2]),
                                                             w[2]["z"][0], w[2]["z"][1]) for w in worst[:6]]
        tf = max((p for p in fc["parts"] if p["side"] == "B" and p["h"]), key=lambda p: p["h"])
        te = max((p for p in esc["parts"] if p["side"] == "F" and p["h"]), key=lambda p: p["h"])
        ev_g.append("any-over-any (ignores plan position): FC %s %.2f + ESC %s %.2f + %.2f = %.2f vs gap %.2f"
                    % (tf["ref"], tf["h"], te["ref"], te["h"], CLEAR_MIN, tf["h"] + te["h"] + CLEAR_MIN, gap))
        chk["gap"] = {"fail": g_f, "ev": ev_g}
        l_f, l_ev = check_legs(bodies, legs, gap, geo["u"])
        lp_f, lp_ev = check_loop(bodies, geo, gap, fc["edge"])
        l_f, l_ev = l_f + lp_f, l_ev + lp_ev
        for g in (jf, je):
            l_ev.append("direction self-test %s J4: %s: %s" % (g["tag"].upper(), "PASS" if g["selftest"][0] else "FAIL",
                                                              g["selftest"][1]))
            if not g["selftest"][0]:
                l_f.append("%s J4 mouth direction self-test: %s" % (g["tag"].upper(), g["selftest"][1]))
        cab = cable_length(geo, gap, jf, je, fc["edge"])
        ev += l_ev
        ev.append("cable: wire exits z %.2f (ESC) and %.2f (FC), %.2f mm apart; bend radius %.2f (min %.2f), "
                  "alpha %.1f deg; loop %.2f + legs %.2f (ESC) + %.2f (FC) = %.1f mm between housings"
                  % (geo["zc"]["esc"], geo["zc"]["fc"], cab["d_mm"], cab["bend_r_mm"], BEND_R_MIN, cab["alpha_deg"],
                     cab["loop_mm"], cab["leg_esc_mm"], cab["leg_fc_mm"], cab["length_mm"]))
        ev.append("loop starts %.2f mm inside the board edge and reaches %.2f mm past it (frame side not checked)"
                  % (cab["loop_start_inside_edge_mm"], cab["loop_past_edge_mm"]))
        perp = (je["u"][1], -je["u"][0])
        p1f, p1e = along(perp, jf["pins"]["1"]), along(perp, je["pins"]["1"])
        mirrored = abs(p1f - p1e) > 0.5
        ev.append("pin 1: FC (%.2f, %.2f), ESC (%.2f, %.2f): %s" % (jf["pins"]["1"] + je["pins"]["1"] + (
            "order mirrored across the loop, as for a bottom-mounted copy: a pin-n-to-pin-n cable takes a half "
            "twist in the loop (no length added)" if mirrored else "same order: the loop needs no twist",)))
        chk["j4_cable"] = {"fail": f + l_f, "ev": ev, "cable": cab}
        res["cable"] = cab
        s_f, near = check_standoff(fc, esc, bodies + list(legs.values()) + [geo["loop"]])
        chk["standoff"] = {"fail": s_f, "ev": ["nearest bodies to a hole centre: " + "; ".join(
            "%s %.2f mm from %s" % (name(b), dd, ref) for dd, ref, b in near)]}
        u_f, u_ev = check_ufl(fc, esc, gap, bodies + list(legs.values()))
        chk["ufl"] = {"fail": u_f, "ev": u_ev}
    res["fails"] = [x for c in chk.values() for x in c["fail"]]
    res["status"] = "PASS" if not res["fails"] else "FAIL"
    return res, (fc, esc, jf, je)


def gap_dependent_pass(fc, esc, jf, je, gap):
    bodies, legs, geo = stack_bodies(fc, esc, gap, jf, je)
    return not (check_gap(bodies, gap)[0] or check_legs(bodies, legs, gap, geo["u"])[0]
                or check_loop(bodies, geo, gap, fc["edge"])[0]
                or check_ufl(fc, esc, gap, bodies + list(legs.values()))[0]
                or check_standoff(fc, esc, bodies + list(legs.values()) + [geo["loop"]])[0])


def selftest(fc_path, esc_path):
    """J4 mouth direction, three ways (exit 1 if any fails):
    1. the STEP model alone puts the SM08B-SRSS-TB mouth on the MP-tab side (model -y = footprint local +y, where
       the library footprint has its MP pads, y +1.875; the signal pads are at -2.0);
    2. on each board, j4_geom()'s pad rule (signal row -> MP tabs) agrees with the STEP model;
    3. the reversed rule (the first version's, MP tabs -> signal row) disagrees on each board, so a flip FAILs."""
    ok = True
    fc, esc = load(fc_path, "fc"), load(esc_path, "esc")
    m = step_mouth(fc["fps"]["J4"].Models()[0].m_Filename)
    t1 = m == (0.0, -1.0)
    print("selftest 1 STEP model mouth %s (model frame; tails on +y): %s" % (m, "PASS" if t1 else "FAIL"))
    ok &= t1
    for b, tag in ((fc, "fc"), (esc, "esc")):
        g = j4_geom(b, tag)
        t2 = g["selftest"][0]
        sm = step_mouth(b["fps"]["J4"].Models()[0].m_Filename)
        fp = b["fps"]["J4"]
        lx, ly = sm[0], -sm[1]
        if fp.IsFlipped():
            ly = -ly
        v = _to_board(fp, lx, ly)
        t3 = (v[0] * -g["u"][0] + v[1] * -g["u"][1]) < -0.9
        print("selftest 2 %s J4: %s: %s" % (tag.upper(), g["selftest"][1], "PASS" if t2 else "FAIL"))
        print("selftest 3 %s J4: reversed rule %s is rejected: %s" % (tag.upper(), (-g["u"][0], -g["u"][1]),
                                                                    "PASS" if t3 else "FAIL"))
        ok &= t2 and t3
    print("selftest %s" % ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main():
    a = sys.argv
    fc_path = a[a.index("--fc") + 1] if "--fc" in a else os.path.join(ROOT, "gens/fc10/fin/BC46.kicad_pcb")
    esc_path = a[a.index("--esc") + 1] if "--esc" in a else os.path.join(ROOT, "gens/esc5/fin/BC46.kicad_pcb")
    gap = float(a[a.index("--gap") + 1]) if "--gap" in a else GAP_DEFAULT
    if "--selftest" in a:
        return selftest(fc_path, esc_path)
    res, (fc, esc, jf, je) = run(fc_path, esc_path, gap)
    print("stack_fit: FC %s over ESC %s" % (os.path.relpath(fc_path, ROOT), os.path.relpath(esc_path, ROOT)))
    print("assumed: %s; clearance %.2f mm (%s); SH wire O.D. %.1f, bend radius >= %.1f, lead %.1f, plug out %.1f; "
          "U.FL zones +%.1f over / +%.1f under, flex %.2f"
          % (res["assume"]["standoff"], CLEAR_MIN, res["assume"]["clear_min_why"], WIRE_OD, BEND_R_MIN, LEAD,
             PLUG_OUT, UFL_OVER, UFL_UNDER, UFL_FLEX))
    for k in ("outline", "holes", "standoff", "heights", "gap", "j4_cable", "ufl"):
        c = res["checks"].get(k)
        if c is None:
            continue
        print("\n[%s] %s" % (k, "PASS" if not c["fail"] else "FAIL (%d)" % len(c["fail"])))
        for e in c["ev"]:
            print("  " + e)
        for e in c["fail"][:20]:
            print("  FAIL " + e)
    ok = [g for g in STANDARD_GAPS if gap_dependent_pass(fc, esc, jf, je, g)]
    lo, hi = 0.0, 20.0
    if gap_dependent_pass(fc, esc, jf, je, hi):
        for _ in range(30):
            mid = (lo + hi) / 2
            lo, hi = (lo, mid) if gap_dependent_pass(fc, esc, jf, je, mid) else (mid, hi)
        res["min_gap_mm"] = round(hi, 2)
    res["standard_gaps_pass"] = ok
    print("\ngap-dependent checks (standoff, gap, cable channel, U.FL) pass from a %s mm gap; standard lengths "
          "that pass: %s" % (res.get("min_gap_mm", "> 20"), ok or "none"))
    if "--json" in a:
        out = {k: v for k, v in res.items()}
        json.dump(out, open(a[a.index("--json") + 1], "w"), indent=1, default=str)
    print("stack_fit %s at a %.1f mm gap%s" % (res["status"], gap, "" if not res["fails"] else ": %d failures" % len(res["fails"])))
    return 0 if res["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
