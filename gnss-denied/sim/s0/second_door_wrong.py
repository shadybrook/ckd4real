"""Mark K2 of results/second_door/PASS_MARKS.md: accepted matches over 10 m off, and how many came in only through the second way. Usage: python second_door_wrong.py day_second"""
import sys

import india_real as R                                                           # first: thread limits, paths
import numpy as np

lv = sys.argv[1]; tot = [0] * 6
for p in sorted((R.OUT/lv).glob("*.npz")):
    z=np.load(p)
    for k in z.files:
        if not k.endswith("/rows"): continue
        r=z[k]; c={x:r[:,i] for i,x in enumerate(R.COLS)}; ok=c["accepted"]>0; ag=ok&((c["v2_ncc_margin"]==0.15)|(c["v2_ncc_best"]==0.2)); d=np.hypot(c["v2_est_x"]-c["shot_x"],c["v2_est_y"]-c["shot_y"])
        w=ok&(d>10); tot=[a+b for a,b in zip(tot,[ok.sum(),ag.sum(),w.sum(),(w&ag).sum(),(ag&(d>5)).sum(),(ok&~ag&(d>5)).sum()])]
        for i in np.flatnonzero(w): print(k[:-5],"t",c["t"][i],"off",round(d[i],1),"dx,dy",round(c["v2_est_x"][i]-c["shot_x"][i],1),round(c["v2_est_y"][i]-c["shot_y"][i],1),"agree" if ag[i] else "first","used",int(c["used"][i]),"pl",round(c["pl"][i],1),"true",c["true_x"][i].round(),c["true_y"][i].round())
print("accepted, agree only, wrong all, wrong agree, agree over 5 m, first over 5 m",tot, "share agree wrong %",100*tot[3]/tot[1],"all %",100*tot[2]/tot[0])
