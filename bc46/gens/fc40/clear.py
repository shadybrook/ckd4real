"""Drop the tracks / vias of a board that clash after a part move, until KiCad DRC is clean (gens/fc40).
    <KiCad python> tools/kpy.py gens/fc40/clear.py <board.kicad_pcb>
Never touched: locked copper and VBAT / V5 / LDO_IN / VBUS / BUCK_SW / RF / HSE nets (a clash with those is printed; the move must change)."""
import json, os, re, subprocess, sys, pcbnew
f = sys.argv[1]; HARD = re.compile(r"^(HSE_|VBAT$|V5$|LDO_IN|VBUS|BUCK_SW|SX_ANT|SX_RF|PA_|VTX_(ANT|ATT|PAOUT|PAFEED)|ESP_(LNA|TERM))")
for k in range(5):
    o = f + ".clr.json"; subprocess.run([os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli"), "pcb", "drc", "--format", "json", "--all-track-errors", "--severity-error", "--refill-zones", "-o", o, f], capture_output=True)
    vs = json.load(open(o))["violations"]; os.remove(o)
    if not vs: print("clean after", k, "passes"); break
    ids = {i["uuid"] for v in vs for i in v["items"]}; b = pcbnew.LoadBoard(f)
    dead = [t for t in b.GetTracks() if t.m_Uuid.AsString() in ids and not t.IsLocked() and not HARD.match(t.GetNetname())]
    if not dead: print("STUCK:", [(v["type"], [i["description"][:60] for i in v["items"]]) for v in vs][:6]); break
    print("pass %d: %d violations, %d items dropped on %s" % (k, len(vs), len(dead), sorted({t.GetNetname() for t in dead})))
    for t in dead: b.Remove(t)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(f)
sys.stdout.flush(); os._exit(0)
