"""Recorded closed-loop flights without attack: the start against the filter's own story, sampled every 30 s while trusted. chord: as in memory.py (only the straight line between them); path: the same covariance with the way actually flown in between. And jumps in the logged odometry."""
import sys; sys.path.insert(0,"/home/user/gd-vel/gnss-denied/sim/s0")
import json, math, numpy as np, memory, creep; from creep import covariance, MATCH_M; from gates import stage1; from nav_system import GATES; from pathlib import Path; from multiprocessing import Pool
R=Path("/home/user/gd-vel/gnss-denied/results/closed_loop")
def job(p):
    with np.load(p) as f: z={k:f[k] for k in f.files}
    m=json.loads(p.with_suffix(".json").read_text()); t=z["t"].astype(float); O=np.stack([z["odo_x"],z["odo_y"]],1).astype(float); T=np.stack([z["true_x"],z["true_y"]],1).astype(float); init=np.array(m["init_xy"]); sig=m["init_sigma_m"]
    step=np.hypot(*(np.diff(O,axis=0)-np.diff(T,axis=0)).T).max(); M=memory.Memory((tuple(init),sig)); last=-1e9; out=[]
    for i in range(len(t)):
        f=dict(v2_reason=str(z["v2_reason"][i]),v2_ncc_best=float(z["v2_ncc_best"][i]),v2_ncc_margin=float(z["v2_ncc_margin"][i]),v2_agree_m=float(z["v2_agree_m"][i]),v2_raw_std=float(z["v2_raw_std"][i])); ok=stage1(f,GATES)[0]
        M.step(t[i],tuple(O[i]),(float(z["fix_x"][i]),float(z["fix_y"][i])) if ok else None,bool(z["used"][i]),99.0)
        if z["pl"][i]<15 and M.own and t[i]-last>=30:
            last=t[i]; b=M.own.table(); c1,u1=memory.jump(M.origin,b,sig)
            g=np.arange(0,i+1,8); tt=np.r_[t[g],b[:,0]]; oo=np.r_[O[g],b[:,1:3]]; own=np.r_[np.zeros(len(g),int),np.ones(len(b),int)]; own[0]=2; k=np.argsort(tt,kind="stable"); tt,oo,own=tt[k],oo[k],own[k]
            C=covariance(tt,oo); s=np.flatnonzero(own>0); ii=np.stack([2*s,2*s+1],1).ravel(); C=C[np.ix_(ii,ii)]; a=int(np.flatnonzero(own[s]==2)[0]); C[2*a:2*a+2,2*a:2*a+2]+=np.eye(2)*(sig**2-MATCH_M**2)
            y=np.r_[M.origin[:,3:5],b[:,3:5]]; X=np.kron((own[s]==1)[:,None].astype(float),np.eye(2)); G=np.linalg.solve(C,X); N=X.T@G; u=np.linalg.solve(N,G.T@y.ravel()); out.append((t[i]-t[0],c1,float(u@N@u)))
    return p.parent.name,p.stem,step,out
if __name__=="__main__":
    P=[q for s,n in (("s1_confirm",1),("random_sites",4),("random_sites_lock",1)) for q in sorted((R/s).glob("*.npz"))[::n]]
    with Pool(2) as p: X=p.map(job,P,chunksize=2)
    for s in ("s1_confirm","random_sites","random_sites_lock"):
        q=[x for x in X if x[0]==s and x[3]]; a=np.array([v for x in q for v in x[3]]); print(f"{s}: {len(q)} flights with trust, {len(a)} samples; over 6.9: straight line {100*np.mean(a[:,1]>6.9):.1f} %, way flown {100*np.mean(a[:,2]>6.9):.1f} %; flights with any: {sum(any(v[1]>6.9 for v in x[3]) for x in q)} / {sum(any(v[2]>6.9 for v in x[3]) for x in q)}; largest single step of odometry against truth: median {np.median([x[2] for x in q]):.1f} m, most {max(x[2] for x in q):.1f} m")
