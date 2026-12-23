"""Lock (or unlock) every track and via of some nets, so the router treats them as fixed. 23 Dec 2026.
    <KiCad python> tools/kpy.py tools/lock_nets.py <board.kicad_pcb> NET1,NET2,...  [0]"""
import os, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); N = set(sys.argv[2].split(",")); v = len(sys.argv) < 4; n = 0
for t in b.GetTracks():
    if t.GetNetname() in N:
        t.SetLocked(v); n += 1
b.Save(sys.argv[1]); print("%s %d items" % ("locked" if v else "unlocked", n)); sys.stdout.flush(); os._exit(0)
