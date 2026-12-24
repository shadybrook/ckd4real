"""Diagnosis: refused matches where both methods point to the same place, right or wrong, by margin. No threshold is chosen here."""
import sys, pickle, math
from pathlib import Path
sys.path[:0] = [str(Path(__file__).resolve().parent.parent), str(Path(__file__).resolve().parent)]
import numpy as np, why_lost as W, evaluate_gauntlet as eg, start_score as s, nav_system as nav
from gates import stage1
d=pickle.load(open(W.OUT,"rb")); G=[("german",math.hypot(r["v2_est_x"]-r["true_x"],r["v2_est_y"]-r["true_y"])/d["k"],r,d["k"]) for r in d["rows"]]; D=[]
for q in s.dev_sites():
    if eg.map_info(q)["status"]=="certified":
        for l in sorted((eg.GAUNTLET/q).glob("loop*")): D+=[(q,math.hypot(r["v2_est_x"]-r["true_x"],r["v2_est_y"]-r["true_y"]),r,1.0) for r in s.dev_rows(q,l.name) if r["v2_est_x"] is not None and r["v2_ncc_best"] is not None and not (r["v2_reason"] or "").startswith("strip")]
for n,L in (("German",G),("dev",D)):
    R=[x for x in L if not stage1(x[2],nav.GATES)[0] and x[2]["v2_raw_std"]>=4]; print(f"\n{n}: refused {len(R)}, right / wrong when both methods agree within 1, 2, 3 m, by margin")
    for lo,hi in ((-1,.01),(.01,.03),(.03,.06),(.06,.15),(.15,9)):
        print(f"  margin {lo:5.2f} to {hi:4.2f}: "+" | ".join(f"{sum(x[1]<10 for x in q)} / {sum(x[1]>=10 for x in q)}" for q in ([x for x in R if lo<=x[2]["v2_ncc_margin"]<hi and x[2]["v2_agree_m"]<=a] for a in (1,2,3)))+f" | all {sum(lo<=x[2]['v2_ncc_margin']<hi and x[1]<10 for x in R)} / {sum(lo<=x[2]['v2_ncc_margin']<hi and x[1]>=10 for x in R)}")
B=[x for x in D if not stage1(x[2],nav.GATES)[0] and x[2]["v2_raw_std"]>=4 and x[2]["v2_agree_m"]<=2 and x[1]>=10]; print("\ndev wrong ones with agreement within 2 m, by site:",{q:sum(x[0]==q for x in B) for q in sorted({x[0] for x in B})},"errors",np.percentile([x[1] for x in B],[10,50,90]).round(1) if B else "")
