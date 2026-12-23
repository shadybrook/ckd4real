#!/usr/bin/env python3
"""One check suite, one scorecard, for the design-to-fab loop.

    python3 loop/run_checks.py --board a
    python3 loop/run_checks.py --board a --json   # machine output only

Each gate returns PASS, FAIL, BLOCKED_TOOL (a tool is missing on this machine)
or BLOCKED_OWNER (needs a SIGNED line in docs/OWNER_SIGNOFFS.md). The board is
fab-ready only when every gate is PASS. Thresholds come from
docs/requirements.json and loop/fab_capabilities.json; never edit them to
make a gate pass (see loop/LOOP.md).
"""
import argparse, csv, datetime, glob, hashlib, json, os, re, shutil, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQ = json.load(open(os.path.join(ROOT, "docs/requirements.json")))
FAB = json.load(open(os.path.join(ROOT, "loop/fab_capabilities.json")))["four_layer_1oz"]

# Ignored DRC checks that can hide a physical defect. Added by LESSONS.md L1.
FORBIDDEN_DRC_IGNORES = {"missing_courtyard"}


def p(*parts):
    return os.path.join(ROOT, *parts)


# ---------------------------------------------------------------- s-expr helpers
def top_blocks(text, head):
    """Yield the text of each balanced (head ...) block."""
    pat = re.compile(r"\(" + re.escape(head) + r"[\s\"]")
    i = 0
    while True:
        mm = pat.search(text, i)
        if not mm:
            return
        i = mm.start()
        depth, j, in_str = 0, i, False
        while j < len(text):
            c = text[j]
            if c == '"' and text[j - 1] != "\\":
                in_str = not in_str
            elif not in_str:
                if c == "(":
                    depth += 1
                elif c == ")":
                    depth -= 1
                    if depth == 0:
                        break
            j += 1
        yield text[i : j + 1]
        i = j + 1


def prop(block, name):
    m = re.search(r'\(property "%s" "((?:[^"\\]|\\.)*)"' % re.escape(name), block)
    return m.group(1) if m else ""


def footprints(pcb_text):
    out = []
    for b in top_blocks(pcb_text, "footprint"):
        lib = re.match(r'\(footprint "([^"]+)"', b).group(1)
        attr = re.search(r"\(attr ([^)]*)\)", b)
        attr = attr.group(1).split() if attr else []
        layer = re.search(r'\(layer "([FB])\.Cu"\)', b)
        at = re.search(r"\(at ([-\d.]+) ([-\d.]+)", b)
        out.append({
            "ref": prop(b, "Reference"), "value": prop(b, "Value"), "footprint": lib,
            "side": layer.group(1) if layer else "?",
            "x": float(at.group(1)), "y": float(at.group(2)),
            "dnp": "dnp" in attr, "exclude_bom": "exclude_from_bom" in attr,
            "has_courtyard": ('"F.CrtYd"' in b) or ('"B.CrtYd"' in b),
            "pads": [(re.match(r'\(pad "[^"]*" (\w+)', pb).group(1),
                      float(re.search(r"\(drill (?:oval )?([\d.]+)", pb).group(1)) if "(drill" in pb else None)
                     for pb in top_blocks(b, "pad")],
            "block": b,
        })
    return out


def edge_bbox(pcb_text):
    xs, ys = [], []
    for kind in ("gr_line", "gr_rect", "gr_arc"):
        for b in top_blocks(pcb_text, kind):
            if '"Edge.Cuts"' not in b:
                continue
            for m in re.finditer(r"\((?:start|end|mid) ([-\d.]+) ([-\d.]+)\)", b):
                xs.append(float(m.group(1))); ys.append(float(m.group(2)))
    if not xs:
        return None
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------- tool lookup
def find_kicad_cli():
    for c in [shutil.which("kicad-cli"),
              "/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
              "/Volumes/KiCad/KiCad/KiCad.app/Contents/MacOS/kicad-cli",
              os.path.expanduser("~/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli"),
              os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")]:
        if c and os.path.exists(c):
            return [c]
    if shutil.which("docker"):
        r = subprocess.run(["docker", "image", "ls", "-q", "kicad/kicad"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return ["docker", "run", "--rm", "-v", ROOT + ":" + ROOT, "-w", ROOT, "kicad/kicad:10.0", "kicad-cli"]
    return None


# ---------------------------------------------------------------- gates
def g_kicad(board, ctx):
    cli = find_kicad_cli()
    pcb, sch = p(board["source"]), p(board["schematic"])
    if not os.path.exists(pcb):
        return "FAIL", "board file missing: " + board["source"], {}
    if not cli:
        base = p("hw", ctx["id"], "baseline-checks", "drc-routed.json")
        note = ""
        if os.path.exists(base):
            d = json.load(open(base))
            note = " Last recorded run (%s, KiCad %s): %d violations, %d unconnected, %d parity." % (
                d["date"], d["kicad_version"], len(d["violations"]), len(d["unconnected_items"]), len(d["schematic_parity"]))
        return "BLOCKED_TOOL", "kicad-cli not found (install KiCad 10 or pull kicad/kicad:10.0)." + note, {}
    out = p("loop", "out", ctx["out"]); os.makedirs(out, exist_ok=True)
    drc, erc = os.path.join(out, "drc.json"), os.path.join(out, "erc.json")
    subprocess.run(cli + ["pcb", "drc", "--schematic-parity", "--refill-zones", "--severity-error",
                          "--severity-warning", "--format", "json", "-o", drc, pcb], capture_output=True)
    subprocess.run(cli + ["sch", "erc", "--severity-error", "--format", "json", "-o", erc, sch], capture_output=True)
    d, e = json.load(open(drc)), json.load(open(erc))
    nv, nu, npar = len(d["violations"]), len(d["unconnected_items"]), len(d["schematic_parity"])
    errs = sum(1 for s in e["sheets"] for v in s["violations"] if v.get("severity") == "error")
    m = {"drc_violations": nv, "unconnected": nu, "parity": npar, "erc_errors": errs}
    ok = nv == 0 and nu == 0 and npar == 0 and errs == 0
    return ("PASS" if ok else "FAIL"), json.dumps(m), m


def g_drc_ignores(board, ctx):
    pro = json.load(open(p(board["source"]).replace(".kicad_pcb", ".kicad_pro")))
    sev = pro.get("board", {}).get("design_settings", {}).get("rule_severities", {})
    hidden = sorted(k for k in FORBIDDEN_DRC_IGNORES if sev.get(k) == "ignore")
    no_cy = [f["ref"] for f in ctx["fps"] if not f["has_courtyard"] and not f["ref"].startswith(("TP", "H", "MH"))]
    m = {"ignored": hidden, "footprints_without_courtyard": len(no_cy), "examples": no_cy[:12]}
    if hidden and no_cy:
        return "FAIL", "DRC ignores %s while %d footprints have no courtyard (%s...). Overlaps on those parts are invisible to DRC." % (
            hidden, len(no_cy), ", ".join(no_cy[:8])), m
    if no_cy:
        return "FAIL", "%d footprints have no courtyard: %s" % (len(no_cy), ", ".join(no_cy[:8])), m
    note = " (project still sets %s to ignore; harmless while every footprint has one)" % hidden if hidden else ""
    return "PASS", "all %d footprints have courtyards%s" % (len(ctx["fps"]), note), m


def g_dfm(board, ctx):
    pro = json.load(open(p(board["source"]).replace(".kicad_pcb", ".kicad_pro")))
    r = pro["board"]["design_settings"]["rules"]
    t = ctx["pcb"]
    vias = [(float(a), float(b)) for a, b in re.findall(r"\(via\s*\(at [^)]*\)\s*\(size ([\d.]+)\)\s*\(drill ([\d.]+)\)", t)]
    widths = [float(w) for w in re.findall(r"\(segment\s*\(start[^)]*\)\s*\(end[^)]*\)\s*\(width ([\d.]+)\)", t)]
    probs = []
    if r["min_track_width"] < FAB["min_track_mm"]: probs.append("rule min track %.3f < %.3f" % (r["min_track_width"], FAB["min_track_mm"]))
    if r["min_clearance"] < FAB["min_clearance_mm"]: probs.append("rule clearance %.3f < %.3f" % (r["min_clearance"], FAB["min_clearance_mm"]))
    if r["min_copper_edge_clearance"] < FAB["copper_to_routed_edge_mm"]: probs.append("edge clearance below fab")
    if widths and min(widths) < FAB["min_track_mm"]: probs.append("track %.3f below fab" % min(widths))
    for size, drill in set(vias):
        if drill < FAB["min_via_drill_mm"]: probs.append("via drill %.2f" % drill)
        if size < FAB["min_via_diameter_mm"]: probs.append("via size %.2f" % size)
        if size - drill < FAB["via_dia_minus_drill_min_mm"] - 1e-9: probs.append("via %.2f/%.2f ring too thin" % (size, drill))
    m = {"min_track_used": min(widths) if widths else None, "via_types": sorted(set(vias)), "rules": {k: r[k] for k in (
        "min_track_width", "min_clearance", "min_copper_edge_clearance", "min_via_diameter", "min_through_hole_diameter")}}
    return ("FAIL" if probs else "PASS"), ("; ".join(probs) if probs else "rules and used geometry inside JLC 4-layer limits"), m


def g_outline(board, ctx):
    bb = edge_bbox(ctx["pcb"])
    if not bb:
        return "FAIL", "no Edge.Cuts outline", {}
    w, h = round(bb[2] - bb[0], 3), round(bb[3] - bb[1], 3)
    lim = board["outline_max_mm"]
    holes = []
    for f in ctx["fps"]:
        for typ, drill in f["pads"]:
            if typ in ("thru_hole", "np_thru_hole") and drill and drill >= board["mount_hole_min_dia_mm"]:
                holes.append((round(f["x"], 2), round(f["y"], 2), drill))
    pitch = board["mount_pitch_mm"]
    xs = sorted({h_[0] for h_ in holes}); ys = sorted({h_[1] for h_ in holes})
    pitch_ok = len(holes) >= 4 and any(abs((b - a) - pitch) < 0.05 for a in xs for b in xs) and any(abs((b - a) - pitch) < 0.05 for a in ys for b in ys)
    m = {"outline_mm": [w, h], "limit_mm": lim, "mount_holes": holes}
    probs = []
    if w > lim[0] + 1e-6 or h > lim[1] + 1e-6: probs.append("outline %sx%s exceeds %sx%s" % (w, h, lim[0], lim[1]))
    if not pitch_ok: probs.append("no 4-hole %.1f mm mount pattern found" % pitch)
    return ("FAIL" if probs else "PASS"), ("; ".join(probs) if probs else "outline %sx%s mm, %.1f mm mount" % (w, h, pitch)), m


def bom_groups(fps):
    g = {}
    for f in fps:
        if f["exclude_bom"] or not f["ref"] or f["ref"].startswith("#"):
            continue
        k = (f["value"], f["footprint"].split(":")[-1])
        e = g.setdefault(k, {"value": k[0], "footprint": k[1], "refs": [], "dnp": True})
        e["refs"].append(f["ref"])
        e["dnp"] = e["dnp"] and f["dnp"]
    return sorted(g.values(), key=lambda e: e["refs"][0])


def g_bom(board, ctx):
    groups = bom_groups(ctx["fps"])
    bdir = p("hw", ctx["id"], "bom"); os.makedirs(bdir, exist_ok=True)
    with open(os.path.join(bdir, "bom_extracted.csv"), "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["value", "footprint", "qty", "refs", "dnp"])
        for e in groups:
            w.writerow([e["value"], e["footprint"], len(e["refs"]), " ".join(e["refs"]), e["dnp"]])
    parts = {}
    pf = os.path.join(bdir, "parts.csv")
    if os.path.exists(pf):
        for row in csv.DictReader(open(pf)):
            parts[(row["value"], row["footprint"])] = row
    need = [e for e in groups if not e["dnp"]]
    unresolved = []
    for e in need:
        r = parts.get((e["value"], e["footprint"]))
        ok = r and r.get("mpn") and r.get("lcsc") and r.get("stock_checked")
        if ok and r.get("critical", "").lower() == "yes" and not r.get("second_source"):
            ok = False
        if not ok:
            unresolved.append("%s %s (%s)" % (e["value"], e["footprint"], e["refs"][0]))
    m = {"lines": len(need), "unresolved": len(unresolved), "examples": unresolved[:10]}
    if unresolved:
        return "FAIL", "%d of %d BOM lines lack MPN/LCSC/stock (or a second source if critical). e.g. %s" % (
            len(unresolved), len(need), "; ".join(unresolved[:4])), m
    return "PASS", "%d BOM lines resolved" % len(need), m


def g_electrical(board, ctx):
    if ctx["id"] == "board-b":
        r = subprocess.run([sys.executable, "model/one_s_power.py", "--verify"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            return "FAIL", "one_s_power replay mismatch: " + r.stdout.strip()[-200:], {}
        rows = list(csv.DictReader(open(p("evidence/board-b/one-s-power/results.csv"))))
        sel = [x for x in rows if x["arch"] == "buckboost" and x["load"] in ("hover", "punch") and x["verdict"] == "FAIL"]
        return ("FAIL" if sel else "PASS"), ("selected buck-boost path fails: %s" % [x["case"] for x in sel] if sel
                else "1S sweep replays; buck-boost path holds the locked rail at hover and punch"), {}
    if ctx["id"] == "board-c":
        r = subprocess.run([sys.executable, "model/bec_6s.py", "--verify"], cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            return "FAIL", "bec_6s replay mismatch: " + (r.stdout + r.stderr).strip()[-200:], {}
        rows = list(csv.DictReader(open(p("evidence/board-c/bec-6s/results.csv"))))
        bad = [x["case"] for x in rows if x["verdict"].startswith("FAIL") and "beyond requirement" not in x["verdict"]]
        fw = subprocess.run(["sh", "fw/QUADFC_F722/build.sh"], cwd=ROOT, capture_output=True, text=True)
        if fw.returncode != 0:
            bad.append("betaflight QUADFC_F722 build")
        return ("FAIL" if bad else "PASS"), ("failed: %s" % bad if bad else
                "2-6S BEC sweep replays and passes; Betaflight QUADFC_F722 builds"), {"failed": bad}
    cmds = [["model/%s.py" % n, "--verify"] for n in ("accessory_power", "sense_front_end", "motor_isolation", "motor_series", "bec_rating")]
    cmds += [["model/motor_series.py", "--verify-lead"], ["model/qualify.py", "--verify"]]
    if not shutil.which("ngspice"):
        return "BLOCKED_TOOL", "ngspice not found", {}
    bad = []
    for c in cmds:
        r = subprocess.run([sys.executable] + c, cwd=ROOT, capture_output=True, text=True)
        if r.returncode != 0:
            bad.append(" ".join(c))
    return ("FAIL" if bad else "PASS"), ("failed: " + ", ".join(bad) if bad else "%d locked ngspice replays reproduce" % len(cmds)), {"failed": bad}


def signoffs():
    s = {}
    section = None
    for line in open(p("docs/OWNER_SIGNOFFS.md")):
        if line.startswith("## Board A"): section = "a"
        elif line.startswith("## Board B"): section = "b"
        elif line.startswith("## Board C"): section = "c"
        elif line.startswith("## "): section = None
        m = re.match(r"- (\w+): (SIGNED|PENDING)", line)
        if m and section:
            s[(section, m.group(1))] = m.group(2)
    return s


def g_owner(board, ctx):
    s = signoffs()
    need = [k for k in board["owner_signoffs_required"] if k != "ORDER"]
    pend = [k for k in need if s.get((ctx["letter"], k)) != "SIGNED"]
    return ("BLOCKED_OWNER" if pend else "PASS"), ("waiting on: " + ", ".join(pend) if pend else "all pre-order sign-offs present"), {"pending": pend}


def g_fab_package(board, ctx):
    fab = p("hw", ctx["id"], "fab")
    man = os.path.join(fab, "manifest.sha256")
    if not os.path.exists(man):
        return ("BLOCKED_TOOL" if not find_kicad_cli() else "FAIL"), "no fab package yet (run loop/export_fab.py)", {}
    probs, files = [], {}
    for line in open(man):
        h, f = line.split(None, 1); f = f.strip()
        files[f] = h
        fp = os.path.join(fab, f)
        if not os.path.exists(fp) or hashlib.sha256(open(fp, "rb").read()).hexdigest() != h:
            probs.append("%s does not match manifest" % f)
    z = [f for f in files if f.endswith("_gerbers.zip")]
    if not z or "bom_jlc.csv" not in files or "cpl_jlc.csv" not in files:
        probs.append("manifest lacks gerbers zip, bom_jlc.csv or cpl_jlc.csv")
    m = {}
    if z and not probs:
        import zipfile
        with zipfile.ZipFile(os.path.join(fab, z[0])) as zz:
            names = zz.namelist()
            cu = [n for n in names if re.search(r"_Cu\.(gtl|gbl|g\d)$", n)]
            drl = [n for n in names if n.endswith(".drl")]
            edge = zz.read([n for n in names if "Edge_Cuts" in n][0]).decode()
        pts = re.findall(r"^X(-?\d+)Y(-?\d+)D0[12]\*", edge, re.M)      # coordinates only, not the %FS header
        xs = [int(x) / 1e6 for x, _ in pts]
        ys = [int(y) / 1e6 for _, y in pts]
        size = (round(max(xs) - min(xs), 3), round(max(ys) - min(ys), 3))
        m = {"copper_layers": len(cu), "drill_files": drl, "outline_mm": size}
        if len(cu) != board.get("layers", 4):
            probs.append("%d copper Gerbers, board needs %d" % (len(cu), board.get("layers", 4)))
        lim = board.get("outline_max_mm")
        if lim and (size[0] > lim[0] + 1e-6 or size[1] > lim[1] + 1e-6):
            probs.append("Gerber outline %s exceeds %s" % (size, lim))
        if not drl:
            probs.append("no drill file in zip")
        r = subprocess.run([sys.executable, "loop/export_fab.py", "--board", ctx["letter"], "--verify"],
                           cwd=ROOT, capture_output=True, text=True)
        if r.returncode:
            probs.append("re-export differs from manifest: " + r.stdout.strip()[-120:])
    return ("FAIL" if probs else "PASS"), ("; ".join(probs) if probs else
            "package reproduces byte-for-byte; %d copper layers, outline %s mm, drill %s" % (
                m["copper_layers"], m["outline_mm"], ",".join(m["drill_files"]))), m


def cap_uF(value):
    """Capacitance in uF from a KiCad value or a known MPN; None if unknown."""
    v = value.strip()
    m = re.match(r"T5\d\d[A-Z](\d)(\d)(\d)", v)           # KEMET tantalum code, pF
    if m:
        return int(m.group(1) + m.group(2)) * 10 ** int(m.group(3)) / 1e6
    m = re.match(r"GRM\d{2}\w{5}(\d)(\d)(\d)", v)      # Murata, pF code
    if m:
        return int(m.group(1) + m.group(2)) * 10 ** int(m.group(3)) / 1e6
    m = re.match(r"[A-Z]{3}\d{3}\w{3}(\d)(\d)(\d)", v)       # Taiyo Yuden
    if m:
        return int(m.group(1) + m.group(2)) * 10 ** int(m.group(3)) / 1e6
    m = re.match(r"(\d+(?:\.\d+)?)\s*([pnu])(\d*)", v.replace("µ", "u"))
    if m:
        num = float(m.group(1) + ("." + m.group(3) if m.group(3) else ""))
        return num * {"p": 1e-6, "n": 1e-3, "u": 1.0}[m.group(2)]
    return None


def netmap(fps):
    nets = {}
    for f in fps:
        for pb in top_blocks(f["block"], "pad"):
            m = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', pb)
            if m:
                nets.setdefault(m.group(1), set()).add(f["ref"])
    return nets


def g_model_parity(board, ctx):
    spec = p("loop", "model_parity_%s.json" % ctx["id"])
    if not os.path.exists(spec):
        return "FAIL", "no model-parity spec for this board (loop/model_parity_%s.json)" % ctx["id"], {}
    s = json.load(open(spec))
    nets, byref = netmap(ctx["fps"]), {f["ref"]: f for f in ctx["fps"]}
    probs, m = [], {}
    for net, (need, why) in s.get("net_capacitance_min_uF", {}).items():
        caps = [r for r in nets.get(net, ()) if r.startswith("C") and not byref[r]["dnp"]]
        total = sum(cap_uF(byref[r]["value"]) or 0 for r in caps)
        m[net] = {"total_uF": round(total, 2), "caps": sorted(caps)}
        if total + 1e-9 < need:
            probs.append("%s has %.1f uF (%s), model needs >= %g uF: %s" % (net, total, ",".join(sorted(caps)) or "none", need, why))
    for val, net, why in s.get("part_on_net", []):
        if not any(byref[r]["value"] == val for r in nets.get(net, ())):
            probs.append("%s not on %s (%s)" % (val, net, why))
    for ref, val in s.get("ref_values", {}).items():
        if ref not in byref or byref[ref]["value"] != val:
            probs.append("%s is %s, model assumes %s" % (ref, byref.get(ref, {}).get("value"), val))
    return ("FAIL" if probs else "PASS"), ("; ".join(probs) if probs else "board matches the modeled circuit"), m


def g_power_width(board, ctx):
    spec = board.get("power_nets_min_width_mm")
    if not spec:
        return "FAIL", "no power-net width rule for this board in requirements.json", {}
    pads = []
    for f in ctx["fps"]:
        for pb in top_blocks(f["block"], "pad"):
            m = re.search(r"\(at ([-\d.]+) ([-\d.]+)", pb)
            if m:  # pad positions are footprint-relative; approximate with footprint origin + offset (rotation ignored)
                pads.append((f["x"] + float(m.group(1)), f["y"] + float(m.group(2))))
    def near_pad(x, y):
        return any((x - px) ** 2 + (y - py) ** 2 < 1.0 for px, py in pads)
    thin = {}
    for b in top_blocks(ctx["pcb"], "segment"):
        net = re.search(r'\(net (?:\d+ )?"([^"]*)"\)', b)
        if not net or net.group(1) not in spec["nets"]:
            continue
        (x1, y1), (x2, y2) = [tuple(map(float, m)) for m in re.findall(r"\((?:start|end) ([-\d.]+) ([-\d.]+)\)", b)]
        w = float(re.search(r"\(width ([\d.]+)\)", b).group(1))
        layer = re.search(r'\(layer "([^"]+)"\)', b).group(1)
        need = spec["outer"] if layer in ("F.Cu", "B.Cu") else spec["inner"]
        length = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
        if w + 1e-9 < need and not (near_pad(x1, y1) and near_pad(x2, y2) and length < 1.0):
            thin[net.group(1)] = round(thin.get(net.group(1), 0) + length, 2)
    if thin:
        return "FAIL", "power nets routed below width rule (mm of track): %s" % json.dumps(thin), {"thin_mm": thin}
    return "PASS", "power nets meet width rule", {}


def g_pinmap(board, ctx):
    if ctx["id"] != "board-c":
        return "FAIL", "no pin-map spec for this board yet", {}
    sys.path.insert(0, p("loop"))
    import check_pinmap
    rows, fails = check_pinmap.run(ctx["letter"])
    return ("FAIL" if fails else "PASS"), ("; ".join(fails[:4]) if fails else
            "%d firmware pins reach the right nets, parts and connectors; motor timers match KAKUTEF7MINIV3" % len(rows)), {"fails": fails}


def g_virtual_boot(board, ctx):
    if ctx["id"] != "board-c":
        return "FAIL", "no virtual board for this board yet", {}
    r = subprocess.run([sys.executable, "sim/board-c/boot.py"], cwd=ROOT, capture_output=True, text=True, timeout=400)
    try:
        res = json.load(open(p("evidence/board-c/virtual-boot/result.json")))
    except Exception as ex:
        return "FAIL", "no result: %r %s" % (ex, r.stdout[-200:]), {}
    bad = [k for k, v in res["checks"].items() if not v]
    return ("PASS" if res["pass"] else "FAIL"), ("failed: %s" % bad if bad else
            "Renode: F722 ELF boots to scheduler, firmware detects ICM-42688-P (SPI1) and BMP581 (I2C1), flash probed on SPI2 "
            "(flash ID tool-limited, LIMITS.md)"), {"checks": res["checks"]}


GATES = [("kicad_erc_drc_parity", g_kicad), ("courtyard_visibility", g_drc_ignores), ("jlc_dfm", g_dfm), ("power_trace_width", g_power_width),
         ("outline_mount", g_outline), ("bom_orderable", g_bom), ("electrical_replay", g_electrical), ("pinmap_parity", g_pinmap), ("virtual_boot", g_virtual_boot), ("model_board_parity", g_model_parity),
         ("owner_signoffs", g_owner), ("fab_package", g_fab_package)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", choices=["a", "b", "c"], required=True)
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--cand", help="score a candidate folder holding a copy of the board's cad files")
    a = ap.parse_args()
    board = dict(REQ["boards"][a.board])
    ctx = {"id": "board-" + a.board, "letter": a.board, "out": "board-" + a.board}
    if a.cand:
        cand = os.path.abspath(a.cand)
        board["source"] = os.path.relpath(os.path.join(cand, os.path.basename(board["source"])), ROOT)
        board["schematic"] = os.path.relpath(os.path.join(cand, os.path.basename(board["schematic"])), ROOT)
        ctx["out"] = os.path.relpath(cand, p("loop", "out"))
    if os.path.exists(p(board["source"])):
        ctx["pcb"] = open(p(board["source"])).read()
        ctx["fps"] = footprints(ctx["pcb"])
    results = []
    for name, fn in GATES:
        if "pcb" not in ctx and name not in ("owner_signoffs", "electrical_replay", "pinmap_parity", "virtual_boot"):
            results.append({"gate": name, "status": "FAIL", "detail": "board file missing: " + board["source"]})
            continue
        try:
            st, detail, metrics = fn(board, ctx)
        except Exception as ex:  # a crashing check is a failing check
            st, detail, metrics = "FAIL", "check crashed: %r" % ex, {}
        results.append({"gate": name, "status": st, "detail": detail, "metrics": metrics})
    card = {"board": board["name"], "time": datetime.datetime.now().isoformat(timespec="seconds"),
            "fab_ready": all(r["status"] == "PASS" for r in results), "gates": results}
    out = p("loop", "out", ctx["out"]); os.makedirs(out, exist_ok=True)
    json.dump(card, open(os.path.join(out, "scorecard.json"), "w"), indent=2)
    with open(p("loop", "history.jsonl"), "a") as fh:
        fh.write(json.dumps({"time": card["time"], "board": a.board, "cand": a.cand,
                             "status": {r["gate"]: r["status"] for r in results}}) + "\n")
    if a.json:
        print(json.dumps(card, indent=2))
    else:
        print("%s  fab_ready=%s" % (board["name"], card["fab_ready"]))
        for r in results:
            print("  %-22s %-13s %s" % (r["gate"], r["status"], r["detail"][:160]))
    sys.exit(0 if card["fab_ready"] else 1)


if __name__ == "__main__":
    main()
