"""Extract STM32G473CEUx (UFQFPN48) pins and alternate functions from KiCad's symbol library."""
import json, re, sys
sys.path.insert(0, "gen")
from sexp import loads, Sym
LIB = "/Volumes/KiCad/KiCad/KiCad.app/Contents/SharedSupport/symbols/MCU_ST_STM32G4.kicad_sym"
lib = loads(open(LIB).read())
syms = {s[1]: s for s in lib if isinstance(s, list) and s and s[0] == Sym("symbol")}
def resolve(name):
    s = syms[name]
    for it in s:
        if isinstance(it, list) and it and it[0] == Sym("extends"):
            return resolve(it[1])
    return s
def walk(node):
    if isinstance(node, list):
        if node and node[0] == Sym("pin"):
            yield node
        for n in node:
            yield from walk(n)
pins = {}
for p in walk(resolve("STM32G473CEUx")):
    name = num = None; alts = []
    for it in p:
        if isinstance(it, list) and it:
            if it[0] == Sym("name"): name = it[1]
            elif it[0] == Sym("number"): num = it[1]
            elif it[0] == Sym("alternate"): alts.append(it[1])
    pins[num] = {"name": name, "alts": alts}
json.dump(pins, open("study/g473ceu_pins.json", "w"), indent=1, sort_keys=True)
print(len(pins), "pins")
names = sorted({v["name"] for v in pins.values()})
print(" ".join(names))
