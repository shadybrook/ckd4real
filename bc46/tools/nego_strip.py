"""Remove the signal routing of a board, to route it again from nothing (tools/nego.py --secs 90). 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/nego_strip.py <board.kicad_pcb> <netlist.json> [free,nets]      # edits in place: use a copy
Kept: locked copper, zones, every power / rail / plane / RF / HSE / USB net (what tools/nego_extract.py calls fixed)."""
import json, os, re, sys, pcbnew
f, nlf = sys.argv[1:3]; FREE = set(filter(None, sys.argv[3].split(","))) if len(sys.argv) > 3 else set()
nl = json.load(open(nlf)); b = pcbnew.LoadBoard(f)
RF = set(eval(re.search(r"^RF_NETS = (\{[^}]*\})", open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "gen", "bc46.py")).read(), re.M).group(1)))
FIX = (set(nl["power_nets"]) | set(nl.get("rail_nets", [])) | set(nl["plane_nets"].values()) | RF | {"HSE_IN", "HSE_OUT"}) - (FREE - set(nl["power_nets"]))
dead = [t for t in b.GetTracks() if not t.IsLocked() and t.GetNetname() not in FIX and not t.GetNetname().startswith("USB_D")]
print("stripped %d of %d items on %d nets" % (len(dead), len(b.GetTracks()), len({t.GetNetname() for t in dead})))
for t in dead:
    b.Remove(t)
pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f); sys.stdout.flush(); os._exit(0)
