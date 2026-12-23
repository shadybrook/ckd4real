import pcbnew, sys
b=pcbnew.LoadBoard(sys.argv[1]); T=pcbnew.ToMM
X0,Y0,X1,Y1=[float(v) for v in sys.argv[3:7]]; S=1000/(X1-X0)
def sx(x): return (x-X0)*S
def sy(y): return (y-Y0)*S
s=['<svg xmlns="http://www.w3.org/2000/svg" width="1000" height="1000" viewBox="0 0 1000 1000"><rect width="100%" height="100%" fill="#fff"/>']
for g in range(int(X0),int(X1)+1): s.append('<line x1="%d" y1="0" x2="%d" y2="1000" stroke="#eee"/><text x="%d" y="10" font-size="11">%d</text>'%(sx(g),sx(g),sx(g)+1,g))
for g in range(int(Y0),int(Y1)+1): s.append('<line x1="0" y1="%d" x2="1000" y2="%d" stroke="#eee"/><text x="1" y="%d" font-size="11">%d</text>'%(sy(g),sy(g),sy(g)-1,g))
for f in b.GetFootprints():
    x,y=T(f.GetPosition().x)-100,T(f.GetPosition().y)-100
    if not (X0-4<x<X1+4 and Y0-4<y<Y1+4): continue
    bot=f.IsFlipped(); pth=any(p.GetAttribute()==pcbnew.PAD_ATTRIB_PTH for p in f.Pads())
    if not (bot or pth): continue
    cy=f.GetCourtyard(pcbnew.B_CrtYd if bot else pcbnew.F_CrtYd)
    bb=cy.BBox() if cy.OutlineCount() else f.GetBoundingBox(False)
    l,t,r,bt=T(bb.GetLeft())-100,T(bb.GetTop())-100,T(bb.GetRight())-100,T(bb.GetBottom())-100
    col="#36c" if bot else "#c63"
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" fill-opacity="%s" stroke="%s"/><text x="%.1f" y="%.1f" font-size="11">%s</text>'%(sx(l),sy(t),(r-l)*S,(bt-t)*S,col,"0.25" if bot else "0.08",col,sx(l)+1,sy(t)+11,f.GetReference()))
for v in b.GetTracks():
    if v.GetClass()=="PCB_VIA":
        x,y=T(v.GetPosition().x)-100,T(v.GetPosition().y)-100
        if X0<x<X1 and Y0<y<Y1: s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#888"/>'%(sx(x),sy(y),0.3*S))
for z in b.Zones():
    if not z.GetIsRuleArea(): continue
    bb=z.GetBoundingBox(); l,t,r,bt=T(bb.GetLeft())-100,T(bb.GetTop())-100,T(bb.GetRight())-100,T(bb.GetBottom())-100
    s.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#f00" fill-opacity="0.07" stroke="#f0f" stroke-dasharray="3"/>'%(sx(l),sy(t),(r-l)*S,(bt-t)*S))
s.append('</svg>'); open(sys.argv[2],'w').write("\n".join(s))
