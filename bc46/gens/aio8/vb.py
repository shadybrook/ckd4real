import sys,math,os,pcbnew,shapely
from shapely.geometry import Point
b=pcbnew.LoadBoard(sys.argv[1]); T=lambda v:pcbnew.ToMM(v)-100
E=[(T(t.GetPosition().x),T(t.GetPosition().y),pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu))) for t in b.GetTracks() if t.GetClass()=="PCB_VIA" and t.GetNetname()=="VBAT"]
near=[v for v in E if math.hypot(v[0]-26,v[1]-39.2)<9]
print("VBAT vias within 9 mm of the shunt pad:",len(near)); print(" ".join("%.1f,%.1f"%v[:2] for v in sorted(near)))
W,H=20,16
for ln in ("B.Cu","In1.Cu","In3.Cu","In6.Cu"):
    ly=b.GetLayerID(ln); occ={}
    for t in b.GetTracks():
        if t.GetNetname()=="VBAT" or not t.IsOnLayer(ly): continue
        for k in range(21):
            x=T(t.GetStart().x)+(T(t.GetEnd().x)-T(t.GetStart().x))*k/20; y=T(t.GetStart().y)+(T(t.GetEnd().y)-T(t.GetStart().y))*k/20; occ[(int(x*2),int(y*2))]="v" if t.GetClass()=="PCB_VIA" else "t"
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.IsOnLayer(ly) and p.GetNetname()!="VBAT":
                bb=p.GetBoundingBox()
                for x in range(int(T(bb.GetLeft())*2),int(T(bb.GetRight())*2)+1):
                    for y in range(int(T(bb.GetTop())*2),int(T(bb.GetBottom())*2)+1): occ[(x,y)]="P"
    print(ln,"x 17..36, y 31..45 (0.5 mm cells)")
    for y in range(62,91): print("%5.1f "%(y/2)+"".join("*" if any(int(v[0]*2)==x and int(v[1]*2)==y for v in near) else occ.get((x,y),".") for x in range(34,73)))
sys.stdout.flush(); os._exit(0)
