"""Delete dangling vias and tracks (KiCad DRC via_dangling / track_dangling, a warning our error-only gate never
sees): unused escape vias and stubs from the build, and stubs the finisher's prune leaves. Repeats until none.
    <kicad python> tools/dangling.py <board.kicad_pcb>
Each round runs in a fresh process (16 Dec 2026): in KiCad 10, after ZONE_FILLER runs, pcbnew's SWIG types break
(Tracks() returns a bare SwigPyObject), so a second round in the same process threw and Python then segfaulted in
Py_FinalizeEx. Rounds 2+ never ran before this fix; round 1's save was always intact.
"""
import json, os, subprocess, sys, tempfile
pcb = sys.argv[1]
cli = os.path.expanduser("~/Applications/KiCad.app/Contents/MacOS/kicad-cli")

def one_round():
    js = tempfile.mktemp(suffix=".json")
    subprocess.run([cli, "pcb", "drc", "--format", "json", "--severity-all", "-o", js, pcb], capture_output=True)
    d = json.load(open(js)); os.remove(js)
    bad = {i["uuid"] for v in d["violations"] if v["type"] in ("via_dangling", "track_dangling") for i in v["items"]}
    n = {"via": 0, "track": 0}
    if bad:
        import pcbnew
        b = pcbnew.LoadBoard(pcb)
        gone = [t for t in b.GetTracks() if t.m_Uuid.AsString() in bad]
        for t in gone:
            n["via" if t.GetClass() == "PCB_VIA" else "track"] += 1
            b.Remove(t)
        if gone:
            pcbnew.ZONE_FILLER(b).Fill(b.Zones())
            b.Save(pcb)
    print("ROUND " + json.dumps(n)); sys.stdout.flush()
    os._exit(0)          # skip interpreter teardown: pcbnew can segfault there

if len(sys.argv) > 2 and sys.argv[2] == "--round":
    one_round()
total = {"via": 0, "track": 0}
for rnd in range(6):
    r = subprocess.run([sys.executable, __file__, pcb, "--round"], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if l.startswith("ROUND ")]
    if r.returncode or not line:
        sys.stderr.write(r.stderr[-2000:]); sys.exit("dangling: round %d failed (exit %d)" % (rnd + 1, r.returncode))
    n = json.loads(line[0][6:])
    total["via"] += n["via"]; total["track"] += n["track"]
    if not (n["via"] or n["track"]):
        break
print("dangling removed: %d vias, %d tracks" % (total["via"], total["track"]))
