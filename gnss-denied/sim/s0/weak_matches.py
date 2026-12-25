"""How often are the matches right that the gate throws away, and how often would they agree with a wrong place by chance? Diagnosis on random development sites and dev loop 0 (results/analysis/README.md)."""
import json, numpy as np; from multiprocessing import Pool; from dataclasses import replace
import evaluate_gauntlet as eg, nav_system as nav; from evaluate_v2 import load; from gates import stage1; from strip_eval import SWARM, npz_rows; from estimator import run_filter; from seq_surfaces import dev_sites
def count(rows,bound,name):
    st=np.array([stage1(f,nav.GATES)[0] for f in rows]); has=np.array([f["v2_est_x"] is not None and not f["v2_reason"] and (f["v2_raw_std"] or 0)>0 for f in rows]); weak=has&~st
    Z=np.array([[f["v2_est_x"] or np.nan,f["v2_est_y"] or np.nan] for f in rows],float); T=np.array([[f["true_x"],f["true_y"]] for f in rows]); d=np.hypot(*(Z-T).T); rng=np.random.default_rng(len(name)); hit=0; n=0
    for _ in range(8):
        a,m=rng.uniform(0,2*np.pi),rng.uniform(15,45); q=np.hypot(*(Z-T-m*np.array([np.cos(a),np.sin(a)])).T); hit+=(q[weak]<6).sum(); n+=weak.sum()
    out=run_filter(eg.hide_truth(rows),(rows[0]["prior_x"],rows[0]["prior_y"]),25.0,replace(nav.FILTER,map_bias_bound_m=max(4,bound)),nav.GATES); pl=np.array([o["pl"] for o in out]); e=np.array([[o["est_x"],o["est_y"]] for o in out])
    un=pl>=15; return name,len(rows),weak.sum(),(d[weak]<6).sum(),hit,n,(un&weak&(d<6)).sum(),un.sum(),bound,st.sum()
def job(a):
    site,bound=a; z=np.load(SWARM/"wave1"/f"{site}.npz"); k=sorted({q.split("/")[0] for q in z.files})[0]; return count(npz_rows(z,k),bound,site)
def dj(s): return [count(load(eg.GAUNTLET/s/"loop000"/"frames.csv"),eg.map_info(s)["map_bias_bound_m"],s)]
if __name__=="__main__":
    S=[json.loads(p.read_text()) for p in sorted((SWARM/"wave2_strips").glob("r*.json"))]; S=[d for d in S if d.get("map_status")=="certified" and "error" not in d]
    with Pool(2) as p: R=p.map(job,[(d["site"],d["map_bound_m"]) for d in S],chunksize=4); D=p.map(dj,["chandler","kelso_dunes","badlands","central_valley","idaho_conifer","ozarks"])
    f=lambda R:np.array([r[1:] for r in R],float).sum(0)
    def say(t,R):
        n,w,r,h,m,u,un,_,s=f(R); print(f"{t}: strong {100*s/n:.0f} % of frames, weak {100*w/n:.0f} %; a weak match is within 6 m of the truth {100*r/w:.0f} %, within 6 m of a WRONG place 15 to 45 m off {100*h/m:.2f} % (ratio {r/w/(h/m):.0f}); untrusted frames that have a right weak match: {100*u/un:.0f} %")
    say("163 random sites",R); [say("  dev "+r[0][0],r) for r in D]
    B=json.load(open(eg.ROOT/"results"/"analysis"/"loss_budget.json")); K="matches used, level still too high"; N=sum(r["frames"] for r in B)
    for lo,hi in ((0,4),(4,6),(6,9),(9,99)): q=[r for r in B if lo<=r["bound"]<hi]; print(f"map bound {lo}-{hi} m: {len(q)} sites, available {100*sum(r['available'] for r in q)/sum(r['frames'] for r in q):.0f} %, 'level too high' {100*sum(r['budget'][K] for r in q)/N:.1f} points of all frames")
