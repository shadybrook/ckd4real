import json, sys, pcbnew
b = pcbnew.LoadBoard(sys.argv[1]); T = pcbnew.ToMM
json.dump({f.GetReference(): [round(T(f.GetPosition().x) - 100, 2), round(T(f.GetPosition().y) - 100, 2), "B" if f.IsFlipped() else "F"]
           for f in b.GetFootprints() if f.GetReference() in ("U15", "U14", "U2", "U8", "U10", "U16", "U17", "U13", "U12")}, open(sys.argv[2], "w"))
