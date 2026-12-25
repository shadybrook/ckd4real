"""Matches far off, by how differently the two photos lean (viewing angles from the photos' own data). Usage: python india_places_lean.py"""
import gzip
import json

import numpy as np

import india_places as I

D = json.load(gzip.open(I.sets.OUT / "places_practice.json.gz")); X = []
for r in D:
    J=[json.loads(q.read_text()) for _,q in I.sets.fmow(r) if q.suffix==".json"]; v=[np.tan(np.radians(j["off_nadir_angle_dbl"]))*np.array([np.sin(np.radians(j["target_azimuth_dbl"])),np.cos(np.radians(j["target_azimuth_dbl"]))]) for j in J]
    j=I.judge(r); q=np.array(r["patches"]); ok=j["ok"]|j["ag"]; p=q[ok,2:4]; X.append((r["name"],r["ground"],float(np.hypot(*(v[0]-v[1]))),v[0]-v[1],p,j["d"][ok],[a["off_nadir_angle_dbl"] for a in J]))
u=np.array([x[2] for x in X]); print("shift per metre of height, all places: median %.2f, largest %.2f"%(np.median(u),u.max()))
for lo,hi in ((0,.25),(.25,.5),(.5,.75),(.75,2)):
    s=[x for x in X if lo<=x[2]<hi]; d=np.concatenate([x[5] for x in s]); f=[x for x in s if x[1]=="forest"]; e=np.concatenate([x[5] for x in f]+[[]]); print(f"{lo}-{hi}: places {len(s)}, accepted {len(d)}, off >=10 m {(d>=10).sum()} = {100*(d>=10).mean():.2f} %, >=5 m {100*(d>=5).mean():.1f} %, median {np.median(d):.2f} m, 95 % {np.percentile(d,95):.1f} | forest places {len(f)}, >=10 {(e>=10).sum()} of {len(e)}")
for n in ("v:amusement_park_135","educational_institution_1663","surface_mine_322"):
    x=[x for x in X if x[0]==n][0]; t=np.median(x[4],0); far=x[4][x[5]>=8]-t; far=far*[1,-1]; print(n,"angles",np.round(x[6],1),"per metre",round(x[2],2),"direction of lean (E,N)",(x[3]/x[2]).round(2),"mean shift of far ones (E,N)",far.mean(0).round(1),"-> height",round(float(np.hypot(*far.mean(0))/x[2]),1))
