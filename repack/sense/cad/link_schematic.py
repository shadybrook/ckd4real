"""Check KiCad export pin/net parity and link placed footprints by UUID."""

from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import sexpdata as sx

S = sx.Symbol

def entries(parent, name):
    return [node for node in parent if isinstance(node, list) and node and str(node[0]) == name]

def singleton(parent, name):
    return next(iter(entries(parent, name)), None)

def link(board_file, xml_file, schematic_file):
    schematic = sx.loads(schematic_file.read_text())
    root = singleton(schematic,"uuid")[1]
    xml = ET.parse(xml_file)
    components = {
        node.attrib["ref"]: node for node in xml.findall("./components/comp")
        if node.find("property[@name='exclude_from_board']") is None
    }
    expected = {}
    for net in xml.findall("./nets/net"):
        name = net.attrib["name"]
        for node in net.findall("node"):
            ref = node.attrib["ref"]
            if ref in components:
                expected[(ref,node.attrib["pin"])] = name

    board = sx.loads(board_file.read_text())
    nets = set()
    physical = set()
    for footprint in entries(board, "footprint"):
        reference = next(p for p in entries(footprint,"property") if p[1]=="Reference")
        ref = {"C1P":"TP16", "C1N":"TP17"}.get(reference[2],reference[2])
        reference[2] = ref
        component = components[ref]
        assert ref not in physical
        physical.add(ref)
        assert component.findtext("footprint") == footprint[1], (ref, footprint[1], component.findtext("footprint"))
        for pad in entries(footprint,"pad"):
            current = singleton(pad,"net")
            expected_signal = expected.get((ref,pad[1]))
            if current is None and expected_signal is None:
                continue
            if current is None and expected_signal.startswith("unconnected-("):
                current = [S("net"), expected_signal]
                pad.append(current)
            if current is None:
                raise ValueError(f"{ref} pad {pad[1]} needs a physical connection to {expected_signal}")
            signal = current[-1]
            assert signal == expected_signal, (ref, pad[1], signal, expected_signal)
            nets.add((ref,pad[1]))
        for name in ("path","sheetname","sheetfile"):
            footprint[:] = [value for value in footprint if not (isinstance(value,list) and value and str(value[0])==name)]
        footprint.extend([[S("path"), f"/{root}/{component.findtext('tstamps')}"],
                          [S("sheetname"), component.find("property[@name='Sheetname']").attrib["value"]],
                          [S("sheetfile"), schematic_file.name]])
    if set(expected) != nets or set(components) != physical:
        raise ValueError(f"Parities differ. Schematic-only pins {set(expected)-nets}, "
                         f"PCB-only pins {nets-set(expected)}, schematic-only components {set(components)-physical}")
    board_file.write_text("(kicad_pcb\n"+"\n".join("  "+sx.dumps(n) for n in board[1:])+"\n)\n")
    print(f"Matched {len(physical)} footprints and {len(nets)} connected ref/pin pairs.")

if __name__ == "__main__":
    link(*(Path(a) for a in sys.argv[1:]))
