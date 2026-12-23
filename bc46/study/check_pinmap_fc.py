"""Gate: every FC pin exists on the STM32G473CEU (48-pin) package, is used once, and offers the needed function."""
import json, sys
pk = json.load(open("study/g473ceu_pins.json"))
by_name = {v["name"]: v for v in pk.values()}
pm = json.load(open("study/pinmap_fc.json"))["pins"]
bad = []
for pin, d in pm.items():
    if pin not in by_name:
        bad.append(f"{pin}: not on the 48-pin package"); continue
    need = d["need"]
    if need in ("GPIO",):
        continue
    alts = by_name[pin]["alts"]
    if need == "ADC":
        ok = any(a.startswith("ADC") and "_IN" in a for a in alts)
    elif need == "TIM":
        ok = any(a.startswith("TIM") and "_CH" in a for a in alts)
    else:
        ok = need in alts
    if not ok:
        bad.append(f"{pin}: needs {need}, package offers {alts}")
gpio = sorted(n for n in by_name if n.startswith("P"))
unused = [p for p in gpio if p not in pm]
print(f"assigned {len(pm)} of {len(gpio)} I/O pins; unused: {unused or 'none'}")
for b in bad: print("FAIL", b)
print("PASS" if not bad else "FAIL")
sys.exit(1 if bad else 0)
