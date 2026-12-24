import pcbnew, math, sys
from collections import Counter
b=pcbnew.LoadBoard("cad/BC45.kicad_pcb"); T=pcbnew.ToMM; OX=OY=100
def rect(p):
    bb=p.GetBoundingBox(); return (T(bb.GetLeft())-OX,T(bb.GetTop())-OY,T(bb.GetRight())-OX,T(bb.GetBottom())-OY)
def rpd(r,x,y):
    dx=max(r[0]-x,0,x-r[2]); dy=max(r[1]-y,0,y-r[3]); return math.hypot(dx,dy)
both=[(p.GetNetname(),rect(p),f.GetReference()) for f in b.GetFootprints() for p in f.Pads() if p.IsOnLayer(pcbnew.F_Cu) or p.IsOnLayer(pcbnew.B_Cu)]
vias=[(T(v.GetPosition().x)-OX,T(v.GetPosition().y)-OY,v.GetNetname(),T(v.GetWidth(pcbnew.F_Cu))) for v in b.GetTracks() if v.GetClass()=="PCB_VIA"]
ref=sys.argv[1]; f=b.FindFootprintByReference(ref); cx,cy=T(f.GetPosition().x)-OX,T(f.GetPosition().y)-OY
EV=0.45
for p in f.Pads():
    net=p.GetNetname()
    if not net or net.startswith("unconn") or net in ("GND","3V3_ESC"): continue
    pr=rect(p); pw,ph=pr[2]-pr[0],pr[3]-pr[1]
    if pw>1.5 and ph>1.5: continue
    px,py=T(p.GetPosition().x)-OX,T(p.GetPosition().y)-OY
    if any(n==net and abs(vx-px)<1.6 and abs(vy-py)<1.6 for vx,vy,n,d in vias): continue
    if pw>ph: dx,dy,half=(1 if px>cx else -1),0,pw/2
    else: dx,dy,half=0,(1 if py>cy else -1),ph/2
    out=[]
    for e in (0.3,0.85,1.4,1.95):
        vx,vy=px+dx*(half+e),py+dy*(half+e)
        why=[("pad "+r_+"."+n) for n,r,r_ in both if n!=net and rpd(r,vx,vy)<EV/2+0.15]
        why+=[("via "+n) for ax,ay,n,ad in vias if n!=net and math.hypot(vx-ax,vy-ay)<(EV+ad)/2+0.15]
        out.append("%.2f:%s"%(e,",".join(sorted(set(why)))[:70] or "OK?"))
    print(p.GetNumber(),net,"|"," ; ".join(out))
