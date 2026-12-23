"""Does a routed board carry exactly the circuit of gen/bc46.py? Every (ref, pad, net). 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/board_vs_source.py <board.kicad_pcb> fc|esc
Needed because loop/check_model_parity.py, check_bf_config.py and check_split.py read the source, not a board: their PASS covers a board only
when this passes too."""
import os, subprocess, sys, json, pcbnew
import xml.etree.ElementTree as ET
f, part = sys.argv[1:3]; here = os.path.dirname(os.path.dirname(os.path.abspath(sys.argv[0])))
code = "import sys,json; sys.path.insert(0,%r); import bc46; print('@@'+json.dumps([[p['ref'],str(k),v] for p in bc46.PARTS for k,v in p['nets'].items() if k!='by_name'] + [[p['ref'],'*'+k,v] for p in bc46.PARTS for k,v in (p['nets'].get('by_name') or {}).items()]))" % os.path.join(here, "gen")
o = subprocess.run(["/usr/bin/env", "python3", "-c", code], env=dict(os.environ, BC46_PART=part, PYTHONHOME="", PYTHONPATH=""), capture_output=True, text=True)
if "@@" not in o.stdout: print(o.stderr[-600:]); sys.exit(2)
src = {(r, k): v for r, k, v in json.loads(o.stdout.split("@@")[1])}
b = pcbnew.LoadBoard(f); brd = {}; name = {}
xml = os.path.join(os.path.dirname(f), 'netlist.xml'); part_of = {}     # pin names come from the schematic's own netlist
t = ET.parse(xml).getroot(); lib = {(l.get('lib'), l.get('part')): {} for l in t.iter('libpart')}
for l in t.iter('libpart'):
    for q in l.iter('pin'): lib[(l.get('lib'), l.get('part'))].setdefault(q.get('name'), []).append(q.get('num'))
for c in t.iter('comp'):
    q = c.find('libsource'); part_of[c.get('ref')] = lib.get((q.get('lib'), q.get('part')), {})
for fp in b.GetFootprints():
    for p in fp.Pads():
        n = p.GetNetname()
        if p.GetNumber() and p.IsOnCopperLayer() and n and not n.startswith("unconnected-"): brd.setdefault((fp.GetReference(), p.GetNumber()), set()).add(n.replace("{slash}", "/"))
for (r, k), v in list(src.items()):          # pins the source lists by pin name: every pad with that function
    if k[0] == "*":
        del src[(r, k)]
        for num in part_of.get(r, {}).get(k[1:], ["?" + k[1:]]): src[(r, num)] = v
bad = ["%s.%s source %s, board %s" % (*k, v, sorted(brd.get(k, []))) for k, v in sorted(src.items()) if v and brd.get(k) != {v}]
bad += ["%s.%s only on the board: %s" % (*k, sorted(v)) for k, v in sorted(brd.items()) if k not in src]
for x in bad[:12]: print("  " + x)
print("board_vs_source %s: %d source pins, %d board pads, %s" % (part, len(src), len(brd), "PASS" if not bad else "FAIL (%d)" % len(bad))); sys.stdout.flush(); os._exit(0)
