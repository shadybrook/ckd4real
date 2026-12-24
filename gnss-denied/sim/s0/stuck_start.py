"""Dev, fresh bursts of stuck_shapes.py (25 m and 3 m start): what was known when the false story was believed, and would the start itself have contradicted it (odometry from the start, spec, start error 3 m)?"""
import sys; sys.path.insert(0, ".")
import math, numpy as np, evaluate_gauntlet as eg, nav_system_creep1 as c, memory, stuck_shapes as S; from creep import covariance; from gates import stage1; from evaluate_v2 import load; from seq_surfaces import dev_sites; from multiprocessing import Pool
def job(a):
    site,loop=a; info=eg.map_info(site); R=[]
    if info["status"]!="certified": return R
    with np.load(eg.STRIPS) as z: rows=eg.with_strips(load(eg.GAUNTLET/site/loop/"frames.csv"),z)
    T=np.array([[r["true_x"],r["true_y"]] for r in rows]); O=np.array([[r["odo_x"],r["odo_y"]] for r in rows]); t=np.array([r["t"] for r in rows])
    for k,(sec,lo,hi) in enumerate(S.KINDS):
        rng=np.random.default_rng([2025,k,int(loop[4:]),len(site)]); bad=S.burst(rows,sec,lo,hi,rng)
        if bad is None: continue
        vis=eg.hide_truth(eg.mislead_strips(rows,bad)); start=T[0]+rng.normal(0,3.0,2); hit=np.array([x["v2_est_x"]!=y["v2_est_x"] for x,y in zip(rows,bad)]); i0=int(np.flatnonzero(hit)[0])
        o=c.navigate(vis,tuple(start),3.0,map_info=info); e=np.hypot(*(np.array([[q["est_x"],q["est_y"]] for q in o])-T).T); pl=np.array([q["pl"] for q in o]); H=(pl<15)&(e>15)
        if not H.any(): continue
        h=int(np.flatnonzero(H)[0]); right=sum(stage1(r,c.GATES)[0] and math.hypot(r["v2_est_x"]-x[0],r["v2_est_y"]-x[1])<6 for r,x in zip(rows[:i0],T))
        # bins: the start (frame 0) then the burst up to h
        idx=[i for i in range(i0,h+1) if hit[i]][::8]; f=lambda i:[t[i],*O[i],bad[i]["v2_est_x"]-O[i][0],bad[i]["v2_est_y"]-O[i][1]]; a0=np.array([[t[0],*O[0],*(start-O[0])]]); chi=memory.jump(a0,np.array([f(i) for i in idx]))
        off=np.hypot(bad[i0]["v2_est_x"]-T[i0][0],bad[i0]["v2_est_y"]-T[i0][1])
        R.append((site,loop[-1],sec,int(H.sum()),t[i0],off,right,bool((pl[:i0]<15).any()),t[h]-t[i0],float(e[max(i0-1,0)]),*chi))
    return R
if __name__=="__main__":
    with Pool(1) as p: R=[r for q in p.map(job,[(s,q.name) for s in dev_sites() for q in sorted((eg.GAUNTLET/s).glob("loop*"))],chunksize=1) for r in q]
    for r in sorted(R,key=lambda r:-r[3]): print(f"{r[0][:14]:14s} {r[1]} {r[2]:3d}s haz {r[3]:3d} burst at {r[4]:4.0f}s off {r[5]:5.1f} right before {r[6]:3d} trusted before {int(r[7])} believed-wrong after {r[8]:5.1f}s err before {r[9]:4.1f} | start contradicts: chi2 {r[10]:5.1f} jump {r[11]:5.1f} m")
    print("hazards",sum(r[3] for r in R),"with nothing right before",sum(r[3] for r in R if r[6]==0),"| start contradicts (chi2>6.3) in",sum(r[3] for r in R if r[10]>6.3),"in",sum(r[10]>6.3 for r in R),"of",len(R))
