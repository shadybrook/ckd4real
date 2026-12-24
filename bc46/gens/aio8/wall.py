import sys,math,os,pcbnew
b=pcbnew.LoadBoard(sys.argv[1]); T=pcbnew.ToMM; net=sys.argv[2]
for f in b.GetFootprints():
    for p in f.Pads():
        if p.GetNetname()!=net: continue
        px,py=T(p.GetPosition().x)-100,T(p.GetPosition().y)-100; bb=p.GetBoundingBox()
        print("== pad %s.%s %.2f,%.2f size %.2fx%.2f %s"%(f.GetReference(),p.GetNumber(),px,py,T(bb.GetWidth()),T(bb.GetHeight()),"B" if f.IsFlipped() else "F"))
        out=[]
        for t in b.GetTracks():
            if t.GetNetname()==net: continue
            if t.GetClass()=="PCB_VIA": d=math.hypot(T(t.GetPosition().x)-100-px,T(t.GetPosition().y)-100-py)-T(t.GetWidth(pcbnew.F_Cu))/2
            else:
                a=(T(t.GetStart().x)-100,T(t.GetStart().y)-100); e=(T(t.GetEnd().x)-100,T(t.GetEnd().y)-100); L=(e[0]-a[0])**2+(e[1]-a[1])**2
                u=0 if L==0 else max(0,min(1,((px-a[0])*(e[0]-a[0])+(py-a[1])*(e[1]-a[1]))/L)); d=math.hypot(a[0]+u*(e[0]-a[0])-px,a[1]+u*(e[1]-a[1])-py)-T(t.GetWidth())/2
            if d<1.0:
                where="%s-%s %.2f,%.2f d%.2f/%.2f"%(b.GetLayerName(t.TopLayer()),b.GetLayerName(t.BottomLayer()),T(t.GetPosition().x)-100,T(t.GetPosition().y)-100,T(t.GetWidth(pcbnew.F_Cu)),T(t.GetDrillValue())) if t.GetClass()=="PCB_VIA" else "%s w%.2f %.2f,%.2f>%.2f,%.2f"%((b.GetLayerName(t.GetLayer()),T(t.GetWidth()))+a+e)
                out.append((round(d,2),t.GetNetname(),"L" if t.IsLocked() else "",where))
        for q in b.GetFootprints():
            for r in q.Pads():
                if r.GetNetname()!=net and r.IsOnLayer(p.GetLayer() if not f.IsFlipped() else pcbnew.B_Cu):
                    d=math.hypot(T(r.GetPosition().x)-100-px,T(r.GetPosition().y)-100-py)
                    if d<1.3: out.append((round(d,2),r.GetNetname(),"pad",q.GetReference()+"."+r.GetNumber()+" ctr dist"))
        for o in sorted(out): print("  ",*o)
sys.stdout.flush(); os._exit(0)
