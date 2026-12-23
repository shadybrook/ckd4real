"""Gate placement_local: parts whose function depends on being next to their IC are next to it.

    <KiCad python> bc46/loop/check_placement_local.py [bc46/cad/BC46.kicad_pcb]

Rules (set 12 Dec 2026 before this gate first ran, study/STAGE4.md):
  RF path parts (match, filter, attenuator, DC block, U.FL)   same side as the RF IC, pad within 3.0 mm of a
                                                              pad of that IC or of another part on the path
  Crystal and its load capacitors / series inductor          same side as the IC, within 3.0 mm (a crystal of
                                                              the IC itself; its caps of the IC or the crystal)
  Decoupling capacitor on an IC supply pin                    within 4.0 mm of the IC, either side (via)
  Gate resistor, bootstrap diode and capacitor (ESC)          within 6.0 mm of the gate driver, same side
Distances are pad edge to pad edge (nearest pads).
"""
import math
import sys

import pcbnew

RF_NETS = {"VTX_PAOUT", "VTX_PAFEED", "VTX_ATT_IN", "VTX_ATT_OUT", "PA_IN", "PA_OUT", "VTX_ANT", "ESP_LNA",
           "ESP_TERM", "SX_RFIO", "SX_RF1", "SX_RF2", "SX_ANT"}
XTAL_NETS = {"HSE_IN", "HSE_OUT", "OSD_XI", "OSD_XO", "VTX_X1", "VTX_X2", "ESP_XP", "ESP_XP2", "ESP_XN",
             "SX_TCXO", "SX_XTA"}
RF_IC = {"U14", "U15", "U16", "U17"}


def pads_of(fp):
    return [(p, p.GetNetname()) for p in fp.Pads()]


def gap(a, b):
    """Edge-to-edge distance between two pads' bounding boxes (mm)."""
    ra, rb = a.GetBoundingBox(), b.GetBoundingBox()
    dx = max(0, max(ra.GetLeft(), rb.GetLeft()) - min(ra.GetRight(), rb.GetRight()))
    dy = max(0, max(ra.GetTop(), rb.GetTop()) - min(ra.GetBottom(), rb.GetBottom()))
    return pcbnew.ToMM(math.hypot(dx, dy))


class Ctx:
    """Per-board cache: each part's nets and the parts it is measured against (these depend only on the
    netlist, not on placement), so one part can be re-checked fast while the placer tries spots."""

    def __init__(self, b):
        self.fps = {f.GetReference(): f for f in b.GetFootprints()}
        self.nets = {r: {n for _, n in pads_of(f) if n} for r, f in self.fps.items()}
        self.drv = [r for r in self.fps if self.fps[r].GetValue() == "FD6288Q"]
        self.kind = {}
        for ref in self.fps:
            nets = self.nets[ref]
            ks = []
            if ref[0] in "RCLFDY" or ref.startswith(("FL", "J")):
                is_ic = ref[0] in "UY" or ref.startswith("J")
                if not (is_ic and not ref.startswith(("J", "Y"))):
                    rf, xt = nets & RF_NETS, nets & XTAL_NETS
                    if rf and not ref.startswith("J1"):
                        ks.append(("RF", rf, [r for r in self.fps if r != ref and self.nets[r] & rf]))
                    elif xt and ref[0] in "CLY":
                        cands = [r for r in self.fps if r != ref and self.nets[r] & xt]
                        if ref[0] == "Y":     # a crystal is measured to its IC, not to its own load caps (16 Dec
                            ics = [r for r in cands if r[0] == "U"]     # 2026: Y1 passed 15 mm from the MCU on
                            cands = ics or cands                        # g12); no IC on the nets (TCXO): as before
                        ks.append(("XTAL", xt, cands))
                    elif ref[0] == "C" and "GND" in nets and len(nets) == 2:
                        rail = (nets - {"GND"}).pop()
                        owners = [r for r in self.fps if r[0] == "U" and rail in self.nets[r]]
                        if owners and rail not in ("VBAT", "V5"):
                            ks.append(("DEC", {rail}, owners))
            if ref[0] in "RDC" and any(n.endswith(("_HOA", "_HOB", "_HOC", "_LOA", "_LOB", "_LOC")) or "_VB_" in n
                                       for n in nets):
                ks.append(("GATE", nets, self.drv))
            self.kind[ref] = ks

    def side(self, r):
        return "B" if self.fps[r].IsFlipped() else "F"

    def nearest(self, ref, nets, cands):
        best = (1e9, None)
        for p, n in pads_of(self.fps[ref]):
            if n not in nets:
                continue
            for c in cands:
                for q, m in pads_of(self.fps[c]):
                    if m == n:
                        best = min(best, (gap(p, q), c))
        return best

    def check(self, ref):
        """(checked count, failure lines) for one part."""
        n, out = 0, []
        for kind, nets, cands in self.kind[ref]:
            d, c = self.nearest(ref, nets, cands)
            if kind == "GATE" and c is None:   # gate resistor's far pad is on the gate
                continue
            n += 1
            s, sc = self.side(ref), (self.side(c) if c else None)
            if kind == "RF" and (d > 3.0 or c is None or sc != s):
                out.append("RF   %-5s %s on %s: %.1f mm from %s (%s)" % (ref, sorted(nets), s, d, c, sc))
            elif kind == "XTAL" and (d > 3.0 or c is None or sc != s):
                out.append("XTAL %-5s %s on %s: %.1f mm from %s (%s)" % (ref, sorted(nets), s, d, c, sc))
            elif kind == "DEC" and d > 4.0:
                out.append("DEC  %-5s %s: %.1f mm from nearest %s" % (ref, sorted(nets)[0], d, c))
            elif kind == "GATE" and (d > 6.0 or sc != s):
                out.append("GATE %-5s %.1f mm from %s (%s vs %s)" % (ref, d, c, s, sc))
        return n, out


def evaluate(b, ctx=None):
    """(parts checked, failure lines) for a loaded or in-memory board. pcb_build.py calls this too, so the
    placer's eviction pass works on exactly what this gate fails."""
    ctx = ctx or Ctx(b)
    checked, fails = 0, []
    for ref in ctx.fps:
        n, out = ctx.check(ref)
        checked += n
        fails += out
    return checked, fails


def failing_refs(b):
    return [x.split()[1] for x in evaluate(b)[1]]


def main():
    b = pcbnew.LoadBoard(sys.argv[1] if len(sys.argv) > 1 else "cad/BC46.kicad_pcb")
    checked, fails = evaluate(b)
    for x in fails:
        print("FAIL", x)
    if checked < 50:
        fails.append("only %d parts checked: board not placed?" % checked)
        print("FAIL", fails[-1])
    print("placement_local: %d checked, %s" % (checked, "PASS" if not fails else "FAIL (%d)" % len(fails)))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
