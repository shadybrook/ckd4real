"""What does the proof the filter asks for cost over Indian ground, and what does it buy? Recorded flights of india_real.py through the filter again with other rules, without and with the exam's attacks (two placements). A look, no candidate.
Usage: python india_proof.py [day]      Numbers: results/second_door/PASS_MARKS.md"""
import math
import sys
from dataclasses import replace
from multiprocessing import Pool

import india_real as R                                                           # first: thread limits, paths
import numpy as np

import evaluate_gauntlet as eg
import nav_system as N

VAR={"today":{}, "L17":dict(healthy_pl_m=17.0), "L19":dict(healthy_pl_m=19.0), "L22":dict(healthy_pl_m=22.0), "no skeptic":dict(skeptic=1e-9), "confirm 40 m":dict(confirm_step_m=40.0), "no confirm":dict(confirm_step_m=0.0,skeptic=0.0) }
def rows_of(z,key):
    r=z[key]; c={x:r[:,i] for i,x in enumerate(R.COLS)}; none=lambda v: None if math.isnan(v) else float(v); rows=[]
    for i,why in enumerate(z[key[:-5]+"/reason"]):
        f={x:none(c[x][i]) for x in R.COLS[15:-3]}; f.update(v2_reason=str(why),t=float(c["t"][i]),odo_x=float(c["odo_x"][i]),odo_y=float(c["odo_y"][i]),true_x=float(c["true_x"][i]),true_y=float(c["true_y"][i]),odo_lost=bool(int(c["lost"][i])%2)); rows.append(f)
    return rows,(c["prior_x"][0],c["prior_y"][0])
def one(a):
    p,key,idx=a; rows,x0=rows_of(np.load(p),key); out={}
    base=N.FILTER
    for name,ch in VAR.items():
        N.FILTER=replace(base,**ch)
        try:
            def go(q):
                o=N.navigate([{k:v for k,v in f.items() if k not in ("true_x","true_y")} for f in q],x0,R.START_SIGMA_M,dict(status="certified",map_bias_bound_m=4.0)); return np.array([math.hypot(x["est_x"]-f["true_x"],x["est_y"]-f["true_y"]) for x,f in zip(o,rows)]),np.array([x["pl"] for x in o])
            e,pl=go(rows); h=0
            for j in range(2):
                rng=np.random.default_rng([R.SEED,11,idx,j])
                for q,span in eg.INJECT.items():
                    ee,pp=go(eg.inject(rows,span,rng)); h+=int(((pp<15)&(ee>15)).sum())
            out[name]=(len(rows),int((pl<15).sum()),int(((pl<15)&(e>15)).sum()),int((e>pl).sum()),h)
        except Exception as x: out[name]=(len(rows),0,0,0,repr(x)[:80])
        N.FILTER=base
    return p.stem,out
if __name__=="__main__":
    lv=sys.argv[1] if len(sys.argv)>1 else "day"
    J=[(p,k,i) for i,(p,k) in enumerate((p,k) for p in sorted((R.OUT/lv).glob("*.npz")) for k in np.load(p).files if k.endswith("/rows"))]
    with Pool(2) as pool: Q=pool.map(one,J,chunksize=1)
    for v in VAR:
        t=[q[1][v] for q in Q]; bad=[x[4] for x in t if isinstance(x[4],str)]
        print(f"{v:14s} trusted {100*sum(x[1] for x in t)/sum(x[0] for x in t):.1f} % hazardous {sum(x[2] for x in t)} misleading {sum(x[3] for x in t)} attack hazards (2 placements) {sum(x[4] for x in t if not isinstance(x[4],str))}",bad[:1])
