"""BC46 footprints that KiCad does not ship, generated from the makers' datasheets.

Every footprint here is drawn from a datasheet land pattern, cited in its docstring. None is copied
from another project (licence note in study/PARTS_STAGE2.md). Units are mm, KiCad's frame: x right,
y down, top view, origin at the package centre.

    write_all(out_dir)  ->  writes out_dir/BC46.pretty/*.kicad_mod
"""
from pathlib import Path

LIB = "BC46"


def _head(name, descr, ref_y, val_y, attr="smd"):
    return ['(footprint "%s"\n  (version 20260206)\n  (generator "bc46-gen")\n  (layer "F.Cu")\n' % name,
            '  (descr "%s")\n' % descr,
            '  (property "Reference" "REF**" (at 0 %.3f 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))\n' % ref_y,
            '  (property "Value" "%s" (at 0 %.3f 0) (layer "F.Fab") (effects (font (size 0.5 0.5) (thickness 0.08))))\n' % (name, val_y),
            '  (attr %s)\n' % attr]


def _rect(layer, x0, y0, x1, y1, width=0.05, fill="no"):
    return ('  (fp_rect (start %.4f %.4f) (end %.4f %.4f) (stroke (width %.3f) (type solid)) (fill %s) (layer "%s"))\n'
            % (x0, y0, x1, y1, width, fill, layer))


def _line(layer, x0, y0, x1, y1, width=0.12):
    return ('  (fp_line (start %.4f %.4f) (end %.4f %.4f) (stroke (width %.3f) (type solid)) (layer "%s"))\n'
            % (x0, y0, x1, y1, width, layer))


def _pad(num, x, y, w, h, shape="roundrect", paste_ratio=None, layers='"F.Cu" "F.Mask" "F.Paste"'):
    extra = ""
    if shape == "roundrect":
        extra += " (roundrect_rratio 0.1)"
    if paste_ratio is not None:
        extra += " (solder_paste_margin_ratio %.2f)" % paste_ratio
    return '  (pad "%s" smd %s (at %.4f %.4f) (size %.4f %.4f) (layers %s)%s)\n' % (num, shape, x, y, w, h, layers, extra)


def _keepout(x0, y0, x1, y1, layers='"*.Cu"', tracks="not_allowed", vias="not_allowed", pour="not_allowed"):
    pts = " ".join("(xy %.3f %.3f)" % p for p in ((x0, y0), (x1, y0), (x1, y1), (x0, y1)))
    return ('  (zone (layers %s) (hatch edge 0.5) (connect_pads (clearance 0)) (min_thickness 0.25)\n'
            '    (keepout (tracks %s) (vias %s) (pads allowed) (copperpour %s) (footprints allowed))\n'
            '    (fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) (polygon (pts %s)))\n'
            % (layers, tracks, vias, pour, pts))


def solder_pad(w, h):
    """Bare rectangular solder pad (wire or test pad): courtyard = pad + 0.2 mm, no silk."""
    name = "Pad_%gx%gmm" % (w, h)
    t = _head(name, "Bare solder pad %g x %g mm" % (w, h), -h / 2 - 0.6, h / 2 + 0.6)
    t.append(_pad("1", 0, 0, w, h, shape="rect", layers='"F.Cu" "F.Mask"'))
    t.append(_rect("F.CrtYd", -w / 2 - 0.2, -h / 2 - 0.2, w / 2 + 0.2, h / 2 + 0.2))
    t.append(")\n")
    return name, "".join(t)


def siz340dt():
    """Vishay SiZ340DT, PowerPAIR 3x3 asymmetric dual N-MOSFET (half-bridge).

    Land: Vishay doc 63294 "Recommended minimum pads" (PowerPAIR 3 x 3), checked against the case
    outline (doc 67698): paddle 9 (S1/D2, the switch node, E1 = 0.99) sits by pins 5-8, the D1
    paddle (E2 = 0.52, pin-1 side) by pins 1-4. Pins: 1 G1, 2-4 D1 (+ D1 paddle), 5 G2, 6-8 S2,
    9 S1/D2. Pads with the same function share a number so the symbol has one pin each.
    Keep-out for unrelated tracks 3.5 x 3.5 mm (Vishay) = courtyard."""
    name = "Vishay_PowerPAIR-3x3_SiZ340DT"
    t = _head(name, "Vishay SiZ340DT PowerPAIR 3x3, land per Vishay doc 63294", -2.2, 2.2)
    xs = (-0.975, -0.325, 0.325, 0.975)
    for x, n in zip(xs, ("1", "2", "2", "2")):          # pins 1-4, y = +1.386 (bottom in top view)
        t.append(_pad(n, x, 1.386, 0.45, 0.45))
    for x, n in zip(xs, ("6", "6", "6", "5")):          # pins 8 7 6 5 left to right, y = -1.386
        t.append(_pad(n, x, -1.386, 0.45, 0.45))
    t.append(_pad("2", 0.025, 0.671, 2.45, 0.562, paste_ratio=-0.15))   # D1 paddle
    t.append(_pad("9", 0.025, -0.434, 2.45, 1.036, paste_ratio=-0.2))   # switch node paddle
    t.append(_rect("F.Fab", -1.5, -1.5, 1.5, 1.5, 0.1))
    t.append(_rect("F.CrtYd", -1.75, -1.75, 1.75, 1.75))
    t.append(_line("F.SilkS", -1.6, 1.0, -1.6, 1.75))          # pin-1 side mark, left of pad 1
    t.append(")\n")
    return name, "".join(t)


def tcxo_2016_yxc():
    """YXC YSO510TP 2.0 x 1.6 mm TCXO (OW7EL89CENUNFAYLC-52M). YXC datasheet p2, "Recommended
    soldering pattern": pads 0.6 x 0.8, 1.1 gap across, 0.4 gap between rows. Pin 1 bottom-left,
    counter-clockwise (outline top view): 1 NC (leave open), 2 GND, 3 OUT, 4 VDD."""
    name = "YXC_TCXO_2016"
    t = _head(name, "YXC 2016 TCXO, land per YSO510TP datasheet p2", -1.6, 1.6)
    x, y = 0.55 + 0.3, 0.2 + 0.4
    for n, (sx, sy) in zip("1234", ((-1, 1), (1, 1), (1, -1), (-1, -1))):
        t.append(_pad(n, sx * x, sy * y, 0.6, 0.8))
    t.append(_rect("F.Fab", -1.0, -0.8, 1.0, 0.8, 0.1))
    t.append(_rect("F.CrtYd", -1.4, -1.25, 1.4, 1.25))
    t.append(_line("F.SilkS", -1.35, 0.3, -1.35, 1.2))
    t.append(")\n")
    return name, "".join(t)


def bpf_walsin_1608():
    """Walsin RFBPF1608060K98Q1C 5.8 GHz band-pass filter, 1.6 x 0.8 mm. Walsin PI_..._V01 p2 (P1 input,
    P2 GND centre, P3 output) and p3 land: centre +-0.200 x +-0.300, sides x 0.430..0.680, +-0.275."""
    name = "Walsin_BPF_1608_3pad"
    t = _head(name, "Walsin RFBPF1608 band-pass filter, land per PI_RFBPF1608060K98Q1C_V01 p3", -1.0, 1.0)
    t.append(_pad("1", -0.555, 0, 0.25, 0.55, shape="rect"))
    t.append(_pad("2", 0, 0, 0.40, 0.60, shape="rect"))
    t.append(_pad("3", 0.555, 0, 0.25, 0.55, shape="rect"))
    t.append(_rect("F.Fab", -0.8, -0.4, 0.8, 0.4, 0.1))
    t.append(_rect("F.CrtYd", -0.95, -0.55, 0.95, 0.55))
    t.append(")\n")
    return name, "".join(t)


def antenna_walsin_3216():
    """Walsin RFANT3216120A5T 2.4 GHz chip antenna, 3.2 x 1.6 mm. Walsin ASC_..._V05 p3 land: feed pad
    1.63 x 0.8 (pin 1, joined to the 50 ohm line), 2.3 gap, end pad 0.8 x 1.66 (pin 2, floating, in
    the empty area). The 6 x 6 mm empty area (no copper on any layer) is drawn as a keep-out with
    the antenna's long side on the board edge: the edge is 0.91 mm above the end pad, as in the
    figure. Stage 4 must put this footprint on the board edge."""
    name = "Walsin_ANT_3216_2pad"
    t = _head(name, "Walsin RFANT3216120A5T, land per ASC_RFANT3216120A5T_V05 p3", -2.6, 3.2)
    t.append(_pad("1", -(1.15 + 1.63 / 2), 0, 1.63, 0.8, shape="rect"))
    t.append(_pad("2", 1.15 + 0.4, 0, 0.8, 1.66, shape="rect"))
    t.append(_rect("F.Fab", -1.6, -0.8, 1.6, 0.8, 0.1))
    top = -0.83 - 0.91                                      # board edge
    t.append(_keepout(-1.15, top, -1.15 + 6.0, top + 6.0))
    t.append(_rect("F.CrtYd", -2.95, top, -1.15 + 6.0, top + 6.0))
    t.append(")\n")
    return name, "".join(t)


def bmp581():
    """Bosch BMP581, LGA-10 2.0 x 2.0 mm (Board C's generator, BST-BMP581-DS004-13 section 8)."""
    c, r = 0.7625, 0.5
    side, row = (0.325, 0.30), (0.30, 0.325)
    pads = {"1": (-c, -0.25, side), "2": (-c, 0.25, side), "3": (-r, c, row), "4": (0, c, row), "5": (r, c, row),
            "6": (c, 0.25, side), "7": (c, -0.25, side), "8": (r, -c, row), "9": (0, -c, row), "10": (-r, -c, row)}
    name = "Bosch_LGA-10_2x2mm_P0.5mm_BMP581"
    t = _head(name, "Bosch BMP581 LGA-10 2x2 mm, land pattern per BST-BMP581-DS004-13 Fig. 32", -1.8, 1.8,
              attr="smd allow_soldermask_bridges")
    t.append(_rect("F.Fab", -1.0, -1.0, 1.0, 1.0, 0.1))
    t.append('  (fp_circle (center -0.75 -0.75) (end -0.65 -0.75) (stroke (width 0.05) (type solid)) (fill yes) (layer "F.Fab"))\n')
    t.append(_rect("F.Mask", -1.05, -1.05, 1.05, 1.05, 0.0, "yes"))
    t.append(_rect("F.CrtYd", -1.3, -1.3, 1.3, 1.3))
    for n, (x, y, (w, h)) in pads.items():
        t.append('  (pad "%s" smd roundrect (at %.4f %.4f) (size %.3f %.3f) (layers "F.Cu" "F.Mask" "F.Paste") '
                 '(roundrect_rratio 0.1))\n' % (n, x, y, w, h))
    t.append(_keepout(-1.15, -1.15, 1.15, 1.15, layers='"F.Cu"', tracks="allowed"))
    t.append(_keepout(-0.5, -0.5, 0.5, 0.5, layers='"F.Cu"'))
    t.append(")\n")
    return name, "".join(t)


PAD_SIZES = [(1.0, 1.0), (1.6, 2.4), (3.0, 4.0)]


# ---------------------------------------------------------------- derived from KiCad's own library (CC-BY-SA 4.0
# with the KiCad library exception), not from another project. Read from the installed KiCad at build time.
def _kicad_fp(lib, name):
    import os
    for root in (os.path.expanduser("~/Applications/KiCad.app/Contents/SharedSupport/footprints"),
                 "/Applications/KiCad.app/Contents/SharedSupport/footprints",
                 "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/footprints"):
        f = Path(root) / (lib + ".pretty") / (name + ".kicad_mod")
        if f.exists():
            return f.read_text()
    raise SystemExit("KiCad footprint %s:%s not found" % (lib, name))


def _blocks(text, head):
    """(start, end) of every top-level s-expression in text that starts with head."""
    out, i = [], 0
    while True:
        i = text.find(head, i)
        if i < 0:
            return out
        depth, j = 0, i
        while True:
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append((i, j + 1))
        i = j + 1


def qfn20_se5004l_vias03():
    """SE5004L QFN-20 4 x 4, EP 2.6: KiCad's QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm with 4 thermal vias at
    0.3 mm drill / 0.5 mm (KiCad's ThermalVias variant uses 0.2 mm, under this board's 0.25 mm minimum and
    JLC's surcharge-free size; Board C lesson 8). Vias on a 1.2 mm square inside the 2.6 mm pad."""
    name = "QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm_Vias0.3"
    t = _kicad_fp("Package_DFN_QFN", "QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm")
    t = t.replace('(footprint "QFN-20-1EP_4x4mm_P0.5mm_EP2.6x2.6mm"', '(footprint "%s"' % name, 1)
    vias = "".join('\t(pad "21" thru_hole circle (at %.2f %.2f) (size 0.5 0.5) (drill 0.3) (layers "*.Cu") '
                   '(remove_unused_layers no) (zone_connect 2))\n' % (x, y)
                   for x in (-0.6, 0.6) for y in (-0.6, 0.6))
    k = t.rstrip().rfind(")")
    return name, t[:k] + vias + ")\n"


def x2son4_ep048():
    """TPS7A20 DQN (X2SON-4 1 x 1): KiCad's Texas_X2SON-4_1x1mm_P0.65mm with a 0.48 mm centre land instead of its 0.58 mm one
    (0.12 mm from pins 1-4; the board's pad-to-pad rule is 0.15). TI: the thermal pad "must be soldered to a copper pad area under
    the device", to GND or floating, nothing else. Until 23 Dec 2026 there was no land here (tools/u7_land.py)."""
    name = "Texas_X2SON-4_1x1mm_P0.65mm_EP0.48mm"
    t = _kicad_fp("Package_SON", "Texas_X2SON-4_1x1mm_P0.65mm")
    t = t.replace('(footprint "Texas_X2SON-4_1x1mm_P0.65mm"', '(footprint "%s"' % name, 1)
    for s, e in reversed(_blocks(t, '(pad "5"')):
        t = t[:s] + t[e:]
    k = t.index('(pad "1"')
    return name, t[:k] + ('(pad "5" smd rect (at 0 0 45) (size 0.48 0.48) (layers "F.Cu" "F.Mask" "F.Paste") (solder_mask_margin 0) '
                          '(solder_paste_margin -0.015))\n\t') + t[k:]


def write_all(out):
    lib = Path(out) / (LIB + ".pretty")
    lib.mkdir(parents=True, exist_ok=True)
    made = [solder_pad(w, h) for w, h in PAD_SIZES]
    made += [siz340dt(), tcxo_2016_yxc(), bpf_walsin_1608(), bmp581()]   # Wi-Fi antenna dropped (STAGE3)
    made += [qfn20_se5004l_vias03(), x2son4_ep048()]
    for name, text in made:
        (lib / (name + ".kicad_mod")).write_text(text)
    (Path(out) / "fp-lib-table").write_text(
        '(fp_lib_table\n  (version 7)\n  (lib (name "%s")(type "KiCad")(uri "${KIPRJMOD}/%s.pretty")(options "")'
        '(descr "BC46 generated footprints"))\n)\n' % (LIB, LIB))
    return [n for n, _ in made]


if __name__ == "__main__":
    import sys
    print(write_all(sys.argv[1] if len(sys.argv) > 1 else "."))
