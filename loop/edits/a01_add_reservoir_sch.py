#!/usr/bin/env python3
"""Board A edit A01 (schematic): add the locked 330 uF core reservoir C73 on V5_CORE.

Fixes the model_board_parity failure (LESSONS.md L2). Idempotent: does nothing if C73 exists.
Part: KEMET T520X337M010ATE040, 330 uF 10 V polymer tantalum, 7343-43, 40 mOhm (DigiKey: active).
"""
import sys, uuid
SCH = "hw/board-a/cad/Quad-FC-RevC.kicad_sch"
ROOT_PATH = "/3539d9b8-7360-5763-a270-8f959f0c4b5a"
X, Y = 340.36, 546.1          # empty sheet area right of C72
P1, P2 = Y - 3.81, Y + 3.81    # Device:C_Polarized pin 1 (+) top, pin 2 bottom

s = open(SCH).read()
if '"Reference" "C73"' in s:
    print("C73 already present"); sys.exit(0)
u = lambda: str(uuid.uuid4())
sym_uuid = u()
sym = f'''(symbol (lib_id "Device:C_Polarized") (at {X} {Y} 0) (unit 1) (exclude_from_sim no) (in_bom yes) (on_board yes) (dnp no) (uuid "{sym_uuid}")
 (property "Reference" "C73" (at {X + 7.12:.2f} {Y - 1.27:.2f} 0) (effects (font (size 1.27 1.27))))
 (property "Value" "T520X337M010ATE040" (at {X + 7.12:.2f} {Y + 1.27:.2f} 0) (effects (font (size 1.27 1.27))))
 (property "Footprint" "Capacitor_Tantalum_SMD:CP_EIA-7343-43_Kemet-X" (at {X} {Y} 0) (effects (font (size 1.27 1.27)) (hide yes)))
 (property "Description" "Core reservoir, locked 330 uF (LOCKED_RATINGS.md). Edit A01." (at {X} {Y} 0) (effects (font (size 1.27 1.27)) (hide yes)))
 (pin "1" (uuid "{u()}")) (pin "2" (uuid "{u()}"))
 (instances (project "Quad-FC-RevC" (path "{ROOT_PATH}" (reference "C73") (unit 1)))))
'''
def glabel(name, y, rot, just):
    return f'''(global_label "{name}" (shape passive) (at {X} {y:.2f} {rot}) (effects (font (size 1.016 1.016)) (justify {just})) (uuid "{u()}") (property "Intersheetrefs" "${{INTERSHEET_REFS}}" (at {X} {y:.2f} 0) (effects (font (size 1.27 1.27)) (hide yes))))
'''
add = sym + glabel("V5_CORE", P1, 90, "left") + glabel("GND", P2, 270, "right")
i = s.rfind("(sheet_instances")
if i < 0:
    i = s.rstrip().rfind(")")
s = s[:i] + add + s[i:]
open(SCH, "w").write(s)
print("added C73", sym_uuid)
