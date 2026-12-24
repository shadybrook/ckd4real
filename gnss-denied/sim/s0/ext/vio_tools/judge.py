"""Heading and scale error of a VIO run against the INS, as written in VIO_STUDY.md. Usage: judge.py OUT.txt..."""
import sys,json,math,numpy as np
S=np.load("/home/user/ltc/ins_all.npy",mmap_mode="r"); T0=1654852777; ts=(S[:,0]-T0*1e6)/1e6
def enu(lat,lon,la0,lo0):
    a,e2=6378137.0,0.00669438002290; s=math.sin(math.radians(la0)); M=a*(1-e2)/(1-e2*s*s)**1.5+500; N=a/math.sqrt(1-e2*s*s)+500; dl=np.radians(lon-lo0); f=np.radians(lat); f0=math.radians(la0)
    return N*np.cos(f)*dl-0*dl, M*(f-f0)+N*np.sin(f)*np.cos(f)*dl**2/2                    # local plane, true north at the start
def series(path,w=10.0,velocity=False):
    v=np.loadtxt(path); t=v[:,0]+v[:,23]*0; k=np.searchsorted(ts,t[0]); i=np.interp(t,ts,np.arange(len(ts))); j=i.astype(int); f=i-j
    L=lambda c:np.asarray(S[j,c])*(1-f)+np.asarray(S[np.minimum(j+1,len(S)-1),c])*f
    e,n=enu(L(1),L(2),float(S[k,1]),float(S[k,2])); P=(e-e[0])+1j*(n-n[0]); V=(v[:,1]-v[0,1])+1j*(v[:,2]-v[0,2])
    if velocity: q=v[:,8]+1j*v[:,9]; V=np.concatenate([[0],np.cumsum((q[1:]+q[:-1])/2*np.diff(t))])
    m=int(round(w/np.median(np.diff(t)))); r=(V[m:]-V[:-m])/(P[m:]-P[:-m])
    return t,P,V,r,m,v,L(3)
def change(x,t,lag):
    d=np.median(np.diff(t)); q=int(round(lag/d)); return x[q:]-x[:-q] if q<len(x) else np.array([])
if __name__=="__main__":
    for p,vel in [(p,x) for p in sys.argv[1:] for x in (False,True)]:
        t,P,V,r,m,v,h=series(p,velocity=vel); u=((v[:,24]+v[:,25])>0)[20:].mean()
        if u<0.95: print(f"{p}: NOT A VIO RUN, camera used in {100*u:.0f} % of the pictures only"); continue
        th,k=np.degrees(np.unwrap(np.angle(r))),100*(np.abs(r)-1); T=t[-1]-t[0]; dist=np.abs(np.diff(P)).sum()
        print(f"{p}, {'velocity summed up' if vel else 'positions'}: {T:.0f} s, {dist/1000:.1f} km; end error {abs(V[-1]-P[-1]):.0f} m = {100*abs(V[-1]-P[-1])/dist:.2f} % of distance; height error at the end {v[-1,3]-v[0,3]-(h[-1]-h[0]):.0f} m; camera time offset {1000*v[-1,23]:.1f} ms")
        print(f"  heading error: mean {th.mean():.2f}, std {th.std():.2f}, range {th.min():.2f} to {th.max():.2f} deg; scale: mean {k.mean():.2f}, std {k.std():.2f}, range {k.min():.2f} to {k.max():.2f} %")
        for lag in (10,30,60,120):
            a,b=change(th,t,lag),change(k,t,lag); s1=1.5*math.sqrt(.5)*math.sqrt(2*(1-math.exp(-lag/120)))
            print(f"  change over {lag:3d} s, rms: heading {np.sqrt((a**2).mean()):.2f} deg, scale {np.sqrt((b**2).mean()):.2f} %   | filter assumes {0.11*math.sqrt(lag):.2f} deg, {0.1*math.sqrt(lag):.2f} %; S1 {s1:.2f}")
