"""BC46 gate programming (PLAN.md section 4; plan Phase 6, 21 Dec 2026): can a probe or a soldered wire reach every
pin needed to flash and bring up BC46-FC and BC46-ESC?

    python3 loop/check_programming.py [--fc <board dir>] [--esc <board dir>] [--json out.json]
    python3 loop/check_programming.py --selftest      # breaks copies in a temp dir; each must FAIL

Defaults: --fc gens/fc7/hr, --esc gens/esc2/hr. Each dir holds BC46.kicad_pcb and netlist.json. KiCad python runs
through tools/kpy.py (no KiCad 10 exit crash). Read-only: nothing under the board dirs is written.

A pin counts as REACHED only if all of these hold for one pad:
  - it is a dedicated test pad: footprint BC46:Pad_*, listed in netlist.json with bom False and its net as value;
  - its board net equals netlist.json's value;
  - copper joins it to the target: the MCU pin (by pin number, see PINS) or, for a rail, the rail's main copper
    island (the island holding most of that net's pads). Same net name is not enough: an unrouted pad has the right
    name and no copper (pcbnew CONNECTIVITY_DATA.GetConnectedItems, i.e. the island, zones included);
  - its solder mask is open on its face, and no other footprint's courtyard on that face covers its centre.
A connector pin (J4) or a passive's pad on the same net is printed as a fallback, never counted.

Required (task Phase 6):
  FC  swd_fc     STM32G473 U8: SWDIO (PA13), SWCLK (PA14), NRST (PG10), 3V3 (a VDD pin), GND (EP)
      esp_fc     ESP32-C3 U16: BOOT (GPIO9), U0RXD (GPIO20), U0TXD (GPIO21)
      rails_fc   VBAT, V5, 3V3, 3V3_RF, GND
  ESC swd_esc_N  each AT32F421 (N = 1..4): SWDIO (PA13), SWCLK (PA14), NRST, 3V3_ESC (VDD), GND (VSS / EP)
      rails_esc  VBAT, V5, 3V3_ESC, GND
Info only, not in the verdict: FC BOOT0 (DFU entry), ESP32-C3 CHIP_EN, 3V3_VTX.
Exit 0 = PASS.
"""
import collections, json, os, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
B46 = os.path.normpath(os.path.join(HERE, ".."))
KPY = [os.path.expanduser("~/Applications/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3"),
       os.path.join(B46, "tools", "kpy.py")]

# Pin numbers and where they come from. Checked against the board, so a net put on the wrong pin is caught.
PINS = {
    # study/g473ceu_pins.json (UFQFPN-48): 7 = PG10 (NRST), 36 = PA13, 37 = PA14, 46 = PB8 (BOOT0), 49 = EP;
    # the VDD pins are read from that file at run time
    "STM32G473CEU6": {"SWDIO": "36", "SWCLK": "37", "NRST": "7", "BOOT0": "46", "GND": "49"},
    # gen/bc46.py SYMBOLS["AT32F421K8U7"] (QFN-32): 4 NRST, 23 PA13, 24 PA14, 1 / 17 VDD, 33 VSS (EP)
    "AT32F421K8U7": {"SWDIO": "23", "SWCLK": "24", "NRST": "4", "VDD": "1", "VDD2": "17", "GND": "33"},
    # study/PARTS_STAGE2.md ESP32-C3 table: 7 CHIP_EN, 15 GPIO9 (BOOT), 27 U0RXD, 28 U0TXD
    "ESP32-C3FH4": {"EN": "7", "BOOT": "15", "U0RXD": "27", "U0TXD": "28"},
}

DUMP = r'''
import sys, json, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
b.BuildConnectivity()
c = b.GetConnectivity()
T = lambda v: round(v / 1e6, 3)
fps = list(b.GetFootprints())
cy = {}
for f in fps:
    side = "F" if f.GetLayer() == pcbnew.F_Cu else "B"
    poly = f.GetCourtyard(pcbnew.F_CrtYd if side == "F" else pcbnew.B_CrtYd)
    cy[f.GetReference()] = (side, poly if poly.OutlineCount() else None)
pads, tp = [], {}
for f in fps:
    ref = f.GetReference()
    side = cy[ref][0]
    lib = f.GetFPID().GetLibNickname().wx_str() if hasattr(f.GetFPID().GetLibNickname(), "wx_str") else str(f.GetFPID().GetLibNickname())
    item = f.GetFPID().GetLibItemName()
    item = item.wx_str() if hasattr(item, "wx_str") else str(item)
    for p in f.Pads():
        if not p.GetNumber():
            continue
        ls = p.GetLayerSet()
        row = {"ref": ref, "pin": p.GetNumber(), "net": p.GetNetname(), "side": side, "fp": lib + ":" + item,
               "value": f.GetValue(), "w": T(p.GetSize().x), "h": T(p.GetSize().y),
               "x": T(p.GetPosition().x), "y": T(p.GetPosition().y),
               "mask": bool(ls.Contains(pcbnew.F_Mask) or ls.Contains(pcbnew.B_Mask))}
        pads.append(row)
        if lib == "BC46" and item.startswith("Pad_") or ref.startswith("J"):
            isl = set()
            for it in c.GetConnectedItems(p):
                if it.Type() == pcbnew.PCB_PAD_T:
                    q = pcbnew.Cast_to_PAD(it) if hasattr(pcbnew, "Cast_to_PAD") else it.Cast()
                    isl.add(q.GetParentFootprint().GetReference() + "." + q.GetNumber())
            isl.add(ref + "." + p.GetNumber())
            cover = [r for r, (s, poly) in cy.items() if r != ref and s == side and poly is not None
                     and poly.Contains(pcbnew.VECTOR2I(p.GetPosition()))]
            tp[ref + "." + p.GetNumber()] = {"island": sorted(isl), "covered_by": cover}
print("JSON:" + json.dumps({"pads": pads, "tp": tp}))
'''


def dump(board):
    r = subprocess.run(KPY + ["-", board], input=DUMP, capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith("JSON:")]
    if r.returncode or not line:
        raise SystemExit("pcbnew dump failed for %s:\n%s" % (board, (r.stderr or r.stdout)[-2000:]))
    return json.loads(line[-1][5:])


class Board:
    def __init__(self, d, name):
        self.name, self.dir = name, d
        g = dump(os.path.join(d, "BC46.kicad_pcb"))
        self.pads, self.tp = g["pads"], g["tp"]
        self.nl = {p["ref"]: p for p in json.load(open(os.path.join(d, "netlist.json")))["parts"]}
        self.by_net = collections.defaultdict(list)
        for p in self.pads:
            self.by_net[p["net"]].append(p)
        self.pin = {(p["ref"], p["pin"]): p for p in self.pads}

    def mcu(self, value):
        return sorted(r for r, p in self.nl.items() if p["value"] == value)

    def is_tp(self, p):
        n = self.nl.get(p["ref"])
        return (p["fp"].startswith("BC46:Pad_") and n is not None and n.get("bom") is False
                and n["value"] == p["net"])

    def reach(self, net, target):
        """target: 'REF.PIN' (an MCU pin) or None (rail: its main island). Returns (ok, evidence, fallbacks)."""
        n_net = len(self.by_net.get(net, []))
        hits, misses, fall = [], [], []
        for p in self.by_net.get(net, []):
            k = "%s.%s" % (p["ref"], p["pin"])
            if k not in self.tp:
                continue
            t = self.tp[k]
            if not self.is_tp(p):
                fall.append("%s (%s, %.2fx%.2f %s)" % (k, p["fp"].split(":")[-1], p["w"], p["h"], p["side"]))
                continue
            joined = (target in t["island"]) if target else len(t["island"]) * 2 > n_net
            why = []
            if not joined:
                why.append("no copper to %s (island of %d of %d pads)" % (target or net + "'s main island",
                                                                          len(t["island"]), n_net))
            if not p["mask"]:
                why.append("mask closed")
            if t["covered_by"]:
                why.append("under courtyard of %s" % ",".join(t["covered_by"]))
            tag = "%s %s %.1fx%.1f mm at (%.2f, %.2f)" % (k, p["side"], p["w"], p["h"], p["x"], p["y"])
            (misses if why else hits).append(tag + ("" if not why else ": " + "; ".join(why)))
        for p in self.by_net.get(net, []):          # passive pads big enough to wire to: 0402 or larger
            if p["ref"][0] in "RC" and min(p["w"], p["h"]) >= 0.5 and len(fall) < 4:
                fall.append("%s.%s (%s %.2fx%.2f %s)" % (p["ref"], p["pin"], p["value"], p["w"], p["h"], p["side"]))
        return bool(hits), hits, misses, fall


def item(res, group, label, ok, ev, info=False):
    res.append({"group": group, "item": label, "ok": ok, "info": info, "evidence": ev})


def check_pin(b, res, group, label, ref, pin, want_net=None, info=False):
    p = b.pin.get((ref, pin))
    if p is None:
        item(res, group, label, False, ["%s pin %s not on the board" % (ref, pin)], info)
        return
    net = p["net"]
    pre = "%s.%s net %s" % (ref, pin, net)
    if want_net and net != want_net:
        item(res, group, label, False, [pre + ", expected " + want_net], info)
        return
    if not net or net.startswith("unconnected"):
        item(res, group, label, False, [pre + ": pin not connected"], info)
        return
    ok, hits, miss, fall = b.reach(net, "%s.%s" % (ref, pin))
    ev = [pre] + ["pad " + h for h in hits] + ["pad " + m for m in miss]
    if not hits and not miss:
        ev.append("no test pad on " + net)
    if not ok and fall:
        ev.append("fallback only (not counted): " + ", ".join(fall))
    item(res, group, label, ok, ev, info)


def check_rail_pin(b, res, group, label, ref, rail_pins, info=False):
    """3V3 / GND for SWD: a test pad whose island holds one of the MCU's supply pins."""
    nets = collections.OrderedDict()
    for pin in rail_pins:
        p = b.pin.get((ref, pin))
        if p:
            nets.setdefault(p["net"], []).append(pin)
    if len(nets) != 1:
        item(res, group, label, False, ["%s pins %s on nets %s" % (ref, rail_pins, dict(nets))], info)
        return
    net = next(iter(nets))
    best = None
    for pin in rail_pins:
        ok, hits, miss, fall = b.reach(net, "%s.%s" % (ref, pin))
        if ok or best is None:
            best = (pin, ok, hits, miss, fall)
        if ok:
            break
    pin, ok, hits, miss, fall = best
    ev = ["%s.%s net %s" % (ref, pin, net)] + ["pad " + h for h in hits[:3]] + ["pad " + m for m in miss[:3]]
    if not hits and not miss:
        ev.append("no test pad on " + net)
    if not ok and fall:
        ev.append("fallback only (not counted): " + ", ".join(fall))
    item(res, group, label, ok, ev, info)


def check_rail(b, res, group, net, info=False):
    if net not in b.by_net:
        item(res, group, net, False, ["net %s not on this board" % net], info)
        return
    ok, hits, miss, fall = b.reach(net, None)
    ev = ["%s: %d pads on the board" % (net, len(b.by_net[net]))] + ["pad " + h for h in hits[:3]] + \
         ["pad " + m for m in miss[:3]]
    if not hits and not miss:
        ev.append("no test pad on " + net)
    if not ok and fall:
        ev.append("fallback only (not counted): " + ", ".join(fall))
    item(res, group, net, ok, ev, info)


def run(fc_dir, esc_dir):
    res = []
    fc, esc = Board(fc_dir, "fc"), Board(esc_dir, "esc")
    # ---- FC: STM32G473
    g = fc.mcu("STM32G473CEU6")
    if len(g) != 1:
        item(res, "swd_fc", "MCU", False, ["STM32G473CEU6 parts: %s" % g])
    else:
        u, P = g[0], PINS["STM32G473CEU6"]
        for sig in ("SWDIO", "SWCLK", "NRST"):
            check_pin(fc, res, "swd_fc", sig, u, P[sig], sig)
        g473 = json.load(open(os.path.join(B46, "study", "g473ceu_pins.json")))
        vdd = sorted((k for k, v in g473.items() if v["name"] == "VDD"), key=int)      # 23, 35, 48
        check_rail_pin(fc, res, "swd_fc", "3V3", u, vdd)
        check_rail_pin(fc, res, "swd_fc", "GND", u, [P["GND"]])
        check_pin(fc, res, "info", "FC BOOT0 (DFU entry)", u, P["BOOT0"], "BOOT0", info=True)
    # ---- FC: ESP32-C3
    e = fc.mcu("ESP32-C3FH4")
    if len(e) != 1:
        item(res, "esp_fc", "MCU", False, ["ESP32-C3FH4 parts: %s" % e])
    else:
        u, P = e[0], PINS["ESP32-C3FH4"]
        check_pin(fc, res, "esp_fc", "BOOT (GPIO9)", u, P["BOOT"])
        check_pin(fc, res, "esp_fc", "U0RXD (GPIO20)", u, P["U0RXD"])
        check_pin(fc, res, "esp_fc", "U0TXD (GPIO21)", u, P["U0TXD"])
        check_pin(fc, res, "info", "ESP32-C3 CHIP_EN", u, P["EN"], info=True)
    for net in ("VBAT", "V5", "3V3", "3V3_RF", "GND"):
        check_rail(fc, res, "rails_fc", net)
    check_rail(fc, res, "info", "3V3_VTX", info=True)
    # ---- ESC: 4 x AT32F421, numbered by the E<n>_SWDIO net on PA13
    P = PINS["AT32F421K8U7"]
    mcus = {}
    for u in esc.mcu("AT32F421K8U7"):
        n = esc.pin.get((u, P["SWDIO"]), {}).get("net", "")
        mcus[n[:2] if n.startswith("E") else u] = u
    for n in range(1, 5):
        grp, u = "swd_esc_%d" % n, mcus.get("E%d" % n)
        if not u:
            item(res, grp, "MCU", False, ["no AT32F421 with E%d_SWDIO on pin %s (found %s)" % (n, P["SWDIO"], mcus)])
            continue
        for sig in ("SWDIO", "SWCLK", "NRST"):
            check_pin(esc, res, grp, "%s (%s)" % (sig, u), u, P[sig], "E%d_%s" % (n, sig))
        check_rail_pin(esc, res, grp, "3V3_ESC (%s)" % u, u, [P["VDD"], P["VDD2"]])
        check_rail_pin(esc, res, grp, "GND (%s)" % u, u, [P["GND"]])
    for net in ("VBAT", "V5", "3V3_ESC", "GND"):
        check_rail(esc, res, "rails_esc", net)
    return res


def report(res, fc_dir, esc_dir):
    req = [r for r in res if not r["info"]]
    fails = [r for r in req if not r["ok"]]
    print("programming gate: fc %s, esc %s" % (os.path.relpath(fc_dir, B46), os.path.relpath(esc_dir, B46)))
    group = None
    for r in res:
        if r["group"] != group:
            group = r["group"]
            print("  [%s]" % group)
        tag = ("INFO-OK " if r["ok"] else "INFO-NO ") if r["info"] else ("PASS    " if r["ok"] else "FAIL    ")
        print("    %s %s" % (tag, r["item"]))
        for e in r["evidence"]:
            print("             " + e)
    status = "PASS" if not fails else "FAIL"
    print("programming %s: %d of %d required items reached; %d missing" % (status, len(req) - len(fails), len(req),
                                                                          len(fails)))
    for f in fails:
        print("   missing: %s / %s" % (f["group"], f["item"]))
    return status


SELFTEST = r'''
import sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1])
mode, ref = sys.argv[2], sys.argv[3]
f = b.FindFootprintByReference(ref)
if mode == "cut":                 # delete every track and via touching the pad's net, pad keeps its net name
    net = f.Pads()[0].GetNetCode()
    for t in list(b.GetTracks()):
        if t.GetNetCode() == net:
            b.Remove(t)
elif mode == "drop":              # remove the test pad
    b.Remove(f)
pcbnew.SaveBoard(sys.argv[1], b)
print("JSON:ok")
'''


def selftest(fc_dir, esc_dir):
    cases = [("fc", "cut", "P28", "swd_fc", "SWDIO"),          # SWDIO pad unrouted: name right, no copper
             ("esc", "drop", "P41", "swd_esc_1", "3V3_ESC"),   # the only 3V3_ESC pad gone
             ("fc", "drop", "P42", "esp_fc", "BOOT (GPIO9)")]  # ESP32-C3 boot pad gone
    ok_all = True
    for board, mode, ref, grp, label in cases:
        tmp = tempfile.mkdtemp(prefix="bc46_prog_")
        try:
            dst = {}
            for k, d in (("fc", fc_dir), ("esc", esc_dir)):
                dst[k] = os.path.join(tmp, k)
                os.makedirs(dst[k])
                for f in ("BC46.kicad_pcb", "BC46.kicad_pro", "netlist.json"):
                    if os.path.exists(os.path.join(d, f)):
                        shutil.copy(os.path.join(d, f), dst[k])
            r = subprocess.run(KPY + ["-", os.path.join(dst[board], "BC46.kicad_pcb"), mode, ref], input=SELFTEST,
                               capture_output=True, text=True)
            if "JSON:ok" not in r.stdout:
                raise SystemExit("selftest break failed: %s" % r.stderr[-1500:])
            res = run(dst["fc"], dst["esc"])
            hit = [x for x in res if x["group"] == grp and x["item"].startswith(label)]
            failed = bool(hit) and not hit[0]["ok"]
            fails = [x for x in res if not x["info"] and not x["ok"]]
            print("selftest %s %s on %s copy: %s / %s -> %s (gate FAIL, %d missing)" % (
                mode, ref, board, grp, label, "FAIL as expected" if failed else "NOT CAUGHT", len(fails)))
            for e in (hit[0]["evidence"] if hit else []):
                print("      " + e)
            ok_all &= failed
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print("selftest %s" % ("PASS: every break caught" if ok_all else "FAIL: a break was not caught"))
    return 0 if ok_all else 1


def main():
    a = sys.argv
    fc_dir = a[a.index("--fc") + 1] if "--fc" in a else os.path.join(B46, "gens", "fc7", "hr")
    esc_dir = a[a.index("--esc") + 1] if "--esc" in a else os.path.join(B46, "gens", "esc2", "hr")
    fc_dir, esc_dir = os.path.abspath(fc_dir), os.path.abspath(esc_dir)
    if "--selftest" in a:
        return selftest(fc_dir, esc_dir)
    res = run(fc_dir, esc_dir)
    status = report(res, fc_dir, esc_dir)
    if "--json" in a:
        json.dump({"status": status, "fc": fc_dir, "esc": esc_dir, "items": res},
                  open(a[a.index("--json") + 1], "w"), indent=1)
    return 0 if status == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
