"""Give builder vias on a routed board back the size they have on the placed board (16 Dec 2026).
    <KiCad python> tools/via_restore.py <routed board.kicad_pcb> <placed.kicad_pcb>
KiCad's SES import gives a via its netclass via size, builder vias included (study/SPLIT.md, fc5): gen/pcb_build.py's
merge now undoes that; this applies the same fix to boards merged before it. A via at a builder via's spot (within
2 um, same net) gets the builder's size. The board is edited in place: run it on a copy and check DRC after.
"""
import collections, os, sys
import pcbnew


def main():
    board, placed = pcbnew.LoadBoard(sys.argv[1]), pcbnew.LoadBoard(sys.argv[2])
    near = collections.defaultdict(list)
    for v in placed.GetTracks():
        if v.GetClass() == "PCB_VIA":
            x, y = v.GetPosition().x, v.GetPosition().y
            near[(v.GetNetname(), round(x / 2000), round(y / 2000))].append((x, y, (v.GetWidth(pcbnew.F_Cu), v.GetDrillValue())))
    resized = collections.Counter()
    for v in board.GetTracks():
        if v.GetClass() != "PCB_VIA":
            continue
        x, y, net = v.GetPosition().x, v.GetPosition().y, v.GetNetname()
        hit = [s for i in (-1, 0, 1) for j in (-1, 0, 1) for bx, by, s in near.get((net, round(x / 2000) + i,
               round(y / 2000) + j), []) if abs(bx - x) <= 2000 and abs(by - y) <= 2000]
        if hit and (v.GetWidth(pcbnew.F_Cu), v.GetDrillValue()) != hit[0]:
            resized[net] += 1
            v.SetWidth(hit[0][0])
            v.SetDrill(hit[0][1])
    if resized:
        pcbnew.ZONE_FILLER(board).Fill(board.Zones())
        board.Save(sys.argv[1])
    print("builder vias given their placed size back: %d %s" % (sum(resized.values()), dict(resized)))


if __name__ == "__main__":
    main()
    sys.stdout.flush()
    os._exit(0)                       # KiCad 10 pcbnew can segfault in Py_FinalizeEx after ZONE_FILLER
