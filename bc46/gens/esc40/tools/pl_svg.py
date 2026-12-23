"""python3 pl_svg.py model.txt placement.txt out.png   front (left) and bottom seen from the top (right); fixed grey, MCU groups coloured"""
import re,subprocess,sys
S=40;parts={};cur=None;fix=[];obs=[];circ=[]
for l in open(sys.argv[1]):
    t=l.split()
    if t[0]=='BOARD': S=float(t[1])
    elif t[0]=='FIXC': fix.append((t[1],[float(v) for v in t[2:6]],t[6]))
    elif t[0]=='CIRC': circ.append([float(v) for v in t[1:4]])
    elif t[0]=='OBV': obs.append([float(v) for v in t[1:4]])
    elif t[0]=='PART': cur=t[1]; parts[cur]={'v':t[2]}
    elif t[0]=='POSE': key=(t[1],int(t[2])); parts[cur][key]=([float(v) for v in t[3:7]],[])
    elif t[0]=='PAD': parts[cur][key][1].append([float(v) for v in t[3:7]])
def grp(r):
    m=re.match(r'([CRUTHP]+)(\d+)$',r); k,n=(m.group(1),int(m.group(2))) if m else (r,0)
    if r in('U18','U20','U22','U24'): return ['U18','U20','U22','U24'].index(r)
    if k=='C' and 95<=n<=154: return (n-95)//15
    if k=='R' and 49<=n<=136: return (n-49)//22
    if k=='TH': return n-1
    if k=='P' and 33<=n<=40: return (n-33)//2
    if k=='P' and 48<=n<=51: return n-48
    return 4
col=['#e33','#28f','#2a2','#e8a000','#999']
Z=18;o=['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" font-family="Arial"><rect width="100%%" height="100%%" fill="#fff"/>'%(2*S*Z+30,S*Z)]
R=lambda x0,y0,x1,y1,f,st,op,dx:o.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" stroke="%s" stroke-width=".7" fill-opacity="%s"/>'%(x0*Z+dx,y0*Z,(x1-x0)*Z,(y1-y0)*Z,f,st,op))
for dx,face in((0,'F'),(S*Z+30,'B')):
    R(0,0,S,S,'#f7f7f2','#000',1,dx)
    for x,y,r in circ: o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#ddd" stroke="#555"/>'%(x*Z+dx,y*Z,r*Z))
    for f,r,n in fix:
        if f==face: R(*r,'#d8c8c8' if n in('keepout','pour') else '#c4c4c4','#777',.6,dx); n not in('keepout','pour') and o.append('<text x="%.1f" y="%.1f" font-size="8">%s</text>'%(r[0]*Z+dx+1,r[1]*Z+9,n))
    for x,y,r in obs: o.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#777"/>'%(x*Z+dx,y*Z,r*Z))
for l in open(sys.argv[2]):
    if not l.startswith('PLACE'): continue
    _,r,x,y,rot,face=l.split(); x=float(x);y=float(y);dx=0 if face=='F' else S*Z+30
    c,pads=parts[r][(face,int(float(rot)))]
    R(x+c[0],y+c[1],x+c[2],y+c[3],col[grp(r)],'#000',.35,dx)
    for i,p in enumerate(pads): R(x+p[0],y+p[1],x+p[2],y+p[3],'#000' if i else '#fff','#000',.6,dx)
    o.append('<text x="%.1f" y="%.1f" font-size="9">%s</text>'%((x+c[0])*Z+dx+1,(y+c[1])*Z+9,r))
o.append('</svg>'); f=sys.argv[3]; open(f+'.svg','w').write('\n'.join(o)); subprocess.run(['rsvg-convert','-o',f,f+'.svg'])
