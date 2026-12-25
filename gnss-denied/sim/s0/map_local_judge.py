"""A second judge for M2 of results/india_sets/LOCAL_MARKS.md: plain correlation of 200 m patches instead of phase correlation, which leans to whole pixels (up to 0.4 m). Usage: python map_local_judge.py"""
import sys,math; sys.path.insert(0, str(__import__('pathlib').Path(__file__).resolve().parent))
import numpy as np,cv2,map_local as M
hp=lambda a:a-cv2.GaussianBlur(a,(0,0),12)
def ncc(a,b,x,y,n=200,s=20):
    """a's places minus b's: plain correlation of 200 m patches of 1 m pixels, slightly blurred, against b with 20 m to spare; median of the clear ones"""
    A,B=(hp(cv2.GaussianBlur(q[y:y+1024,x:x+1024],(0,0),1.0)) for q in (a,b)); out=[]
    for j in range(24,1024-n-24,n):
        for i in range(24,1024-n-24,n):
            m=cv2.matchTemplate(B[j-s:j+n+s,i-s:i+n+s],A[j:j+n,i:i+n],cv2.TM_CCOEFF_NORMED); r,c=np.unravel_index(int(m.argmax()),m.shape)
            if m[r,c]<.3 or not(0<r<2*s and 0<c<2*s): continue
            f=lambda p,q,t:.5*(p-t)/(p-2*q+t); dx=c+f(m[r,c-1],m[r,c],m[r,c+1])-s; dy=r+f(m[r-1,c],m[r,c],m[r+1,c])-s; out.append((-dx,dy))
    o=np.array(out).reshape(-1,2); return (*np.median(o,0),len(o)) if len(o)>=5 else None


if __name__ == "__main__":
    I=M.I; I.get=M.no_net; C=[I.Cog("cogs/"+d.name) for d in sorted(I.KEEP.iterdir())]; S=M.sets.CORRIDOR[5]
    P={s:M.corridor(s) for s in S}; F={s:M.Surface(M.local(*P[s],C)) for s in S}; ga,gb=(M.grey(P[s][0]) for s in S)
    V,U=np.mgrid[0:ga.shape[0],0:ga.shape[1]].astype(np.float32); t=cv2.remap(ga,U-4.3,V+np.float32(-2.6),cv2.INTER_LINEAR); print('sign and size check, put in +4.3 / -2.6:',ncc(t,ga,200,6000)); t=cv2.remap(ga,U-.5,V+np.float32(.5),cv2.INTER_LINEAR); print('+0.5/+0.5:',ncc(t,ga,200,6000), 'phase:',M.direct(t,ga,212,6012))
    sa,sb=M.straight(ga,F[S[0]]),M.straight(gb,F[S[1]]); b,a,ph=[],[],[]
    for x,y in M.spots(ga.shape):
        p,q=ncc(ga,gb,x,y),ncc(sa,sb,x,y); d=M.direct(ga,gb,x+12,y+12); e=M.direct(sa,sb,x+12,y+12)
        if p and q: b.append(math.hypot(*p[:2])); a.append(math.hypot(*q[:2]))
        if p and d: ph.append(math.hypot(p[0]-d[0],p[1]-d[1]))
        if len(b)%8==1: print(y,'before',np.round(p[:2],2),'phase',np.round(d[:2],2),'after',np.round(q[:2],2),'phase',np.round(e[:2],2),q[2])
    for n,v in(('before',b),('after',a),('two judges apart, before',ph)): v=np.array(v); print(n,len(v),'median %.2f 95%% %.2f largest %.2f within3 %.1f over4 %d'%(np.median(v),np.percentile(v,95),v.max(),100*(v<=3).mean(),(v>4).sum()))
