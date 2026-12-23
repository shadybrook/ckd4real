# flood from both ends of a net through space free of FIXED copper only (movable nets ignored): where is the wall?
import sys,math,numpy as np,collections
from shapely.geometry import Polygon,Point,LineString
from shapely.strtree import STRtree
import shapely
inp,net=sys.argv[1:3]; X0,Y0,X1,Y1=[float(v) for v in sys.argv[3].split(",")]; G=.05
LN=["F","In1","In3","In6","B"]; NL=5; nid={}; items=[]; pads=[]
for l in open(inp):
    r=l.split()
    if not r: continue
    if r[0]=="N": nid[int(r[1])]=r[2]
    elif r[0]=="S" and r[8]=="1": items.append((int(r[1]),[int(r[2])],LineString([(float(r[4]),float(r[5])),(float(r[6]),float(r[7]))]).buffer(float(r[3])/2),0,None))
    elif r[0]=="V" and r[6]=="1":
        k=int(r[8]); items.append((int(r[1]),range(5) if k<0 else [[0,1],[1,2,3],[3,4]][k],Point(float(r[2]),float(r[3])).buffer(float(r[4])/2),float(r[5]),k))
    elif r[0]=="P":
        q=[float(v) for v in r[6:]]; g=Polygon(list(zip(q[::2],q[1::2]))).buffer(0); items.append((int(r[1]),[int(r[2])],g,-int(r[3]),None))
me=[k for k,v in nid.items() if v==net][0]
xs=np.arange(X0,X1,G); ys=np.arange(Y0,Y1,G); XX,YY=np.meshgrid(xs,ys); P=shapely.points(XX.ravel(),YY.ravel())
tr=np.zeros((NL,XX.size),bool); vi=np.zeros((3,XX.size),bool); who=[{} for _ in range(NL)]
W=[.1,.15,.15,.15,.1]; C=[.1,.15,.15,.15,.1]; VD=[.25,.35,.25]; VH=[.1,.2,.1]; SP=[(0,1),(1,2,3),(3,4)]
box=shapely.box(X0-1,Y0-1,X1+1,Y1+1); T=STRtree(P); own=[]
for n,ls,g,h,k in items:
    if n==me:
        own.append((ls,g)); continue
    if not g.intersects(box): continue
    if n==65001:
        if h==-2:
            for l in ls: tr[l][T.query(g,predicate="dwithin",distance=W[l]/2)]=1
        if h==-3: 
            for v in range(3): vi[v][T.query(g,predicate="dwithin",distance=VD[v]/2)]=1
        continue
    for l in ls:
        d=C[l]+W[l]/2; q=T.query(g,predicate="dwithin",distance=d); tr[l][q]=1
        if h>0 and k in (-1,1): tr[l][T.query(g.centroid,predicate="dwithin",distance=h/2+.25+W[l]/2)]=1
    for v in range(3):
        if set(ls)&set(SP[v]):
            vi[v][T.query(g,predicate="dwithin",distance=.15+VD[v]/2)]=1
            if h>0: vi[v][T.query(g.centroid,predicate="dwithin",distance=h/2+VH[v]/2+.25)]=1
ny,nx=XX.shape
def flood(g,ls):
    seen=np.zeros((NL,XX.size),bool); dq=collections.deque()
    for l in ls:
        for i in T.query(g,predicate="contains"): seen[l][i]=1; dq.append((l,i))
    while dq:
        l,i=dq.popleft(); y,x=divmod(i,nx)
        for a,c in ((1,0),(-1,0),(0,1),(0,-1)):
            u,w=x+a,y+c
            if 0<=u<nx and 0<=w<ny:
                j=w*nx+u
                if not seen[l][j] and not tr[l][j]: seen[l][j]=1; dq.append((l,j))
        for v in range(3):
            if l in SP[v] and not vi[v][i]:
                for m in SP[v]:
                    if not seen[m][i] and not tr[m][i]: seen[m][i]=1; dq.append((m,i))
    return seen
R=[]
for ls,g in own:
    s=flood(g,ls); c=g.centroid; R.append(s); print("from %.2f,%.2f:"%(c.x,c.y)," ".join("%s %.1f mm2"%(LN[l],s[l].sum()*G*G) for l in range(NL)))
    for l in range(NL):
        if s[l].any(): q=np.nonzero(s[l])[0]; print("    ",LN[l],"x %.2f..%.2f y %.2f..%.2f"%(XX.ravel()[q].min(),XX.ravel()[q].max(),YY.ravel()[q].min(),YY.ravel()[q].max()))
if len(R)==2: print("joined" if (R[0]&R[1]).any() else "NOT joined")
