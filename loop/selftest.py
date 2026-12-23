#!/usr/bin/env python3
"""Guards the loop's own parsers against known Board A facts (LESSONS.md L7)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import run_checks as r

t = open(r.p("hw/board-a/cad/Quad-FC-RevC.kicad_pcb")).read()
fps = r.footprints(t)
by = {f["ref"]: f for f in fps}
bb = r.edge_bbox(t)
nets = r.netmap(fps)
checks = {
    "149 footprints": len(fps) == 149,
    "outline 46x46": bb and round(bb[2] - bb[0], 2) == 46.0 and round(bb[3] - bb[1], 2) == 46.0,
    "4 mount holes with drill": sum(1 for f in fps if f["ref"].startswith("H") and f["pads"][0][1]) == 4,
    "R1 is 470R": by["R1"]["value"] == "470R",
    "C72 is 150 uF": r.cap_uF(by["C72"]["value"]) == 150.0,
    "Murata 22 uF code": r.cap_uF("GRM21BC81C226ME44L") == 22.0,
    "U5 on V5_CORE": "U5" in nets["V5_CORE"],
}
# pin-map checker must catch a swapped motor and a moved chip-select (LESSONS L7: test the checker)
import tempfile
import check_pinmap
_mut = open(check_pinmap.CONFIG).read().replace("MOTOR1_PIN           PB0", "MOTOR1_PIN           PB1") \
    .replace("GYRO_1_CS_PIN        PB2", "GYRO_1_CS_PIN        PC4")
with tempfile.NamedTemporaryFile("w", suffix=".h", delete=False) as _t:
    _t.write(_mut)
_orig, check_pinmap.CONFIG = check_pinmap.CONFIG, _t.name
_fails = check_pinmap.run("c")[1]
check_pinmap.CONFIG = _orig
checks["pinmap catches swapped motor"] = any("MOTOR1_PIN" in x for x in _fails)
checks["pinmap catches moved gyro CS"] = any("GYRO_1_CS_PIN" in x for x in _fails)
checks["pinmap clean on real config"] = not check_pinmap.run("c")[1]
# pin-map checker must catch a barometer address strap moved to GND (SDO low = 0x46, not the board's 0x47)
import xml.etree.ElementTree as _ET
_x = _ET.parse(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hw/board-c/cad/netlist.xml"))
_nets = {n.attrib["name"].lstrip("/"): n for n in _x.findall("./nets/net")}
_moved = False
for _nd in list(_nets["BARO_VDD"].findall("node")) if "BARO_VDD" in _nets else []:
    if _nd.attrib["ref"] == "U7" and _nd.attrib["pin"] == "5":
        _nets["BARO_VDD"].remove(_nd); _nets["GND"].append(_nd); _moved = True
with tempfile.NamedTemporaryFile("wb", suffix=".xml", delete=False) as _t2:
    _x.write(_t2)
checks["baro strap mutation applied"] = _moved
checks["pinmap catches baro strap on GND"] = any("U7 pin 5" in x for x in check_pinmap.run("c", _t2.name)[1])
bad = [k for k, v in checks.items() if not v]
print("selftest:", "ok" if not bad else "FAILED " + ", ".join(bad))
sys.exit(1 if bad else 0)
