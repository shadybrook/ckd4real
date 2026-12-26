"""Counts D8 to D10 (PASS_MARKS.md) from the raw flights. Run in sim/s0: python ../../results/india_wide/count_second2.py"""
import json,sys,numpy as np
from collections import Counter
sys.path.insert(0,'.'); import india_wide as W, india_real as R
def load(folder):
    O={}
    for p in sorted((W.OUT/folder).glob("*.json")):
        j=json.loads(p.read_text()); z=np.load(p.with_suffix(".npz"))
        for k in z.files:
            if k.endswith("/rows"): O[p.stem+'/'+k[:-5]]=(j["area"],j["kind"],z[k],z[k[:-5]+"/reason"].astype(str))
    return O
A,B=load("flights"),load("flights_second2"); assert set(A)==set(B) and len(A)==88
c=lambda r,x:r[:,R.COLS.index(x)]
assert all(np.array_equal(c(A[k][2],'true_x'),c(B[k][2],'true_x')) for k in A); print('same flights, same paths: 88')
print('reasons of accepted, old',Counter(x for k in A for x in A[k][3][c(A[k][2],'accepted')>0]).most_common(6)); print('new',Counter(x for k in B for x in B[k][3][c(B[k][2],'accepted')>0]).most_common(8))
D={a:W.C[a]["difficulty"] for a in W.AREAS}
def lone(r): return (c(r,'accepted')>0)&(np.isclose(c(r,'v2_ncc_margin'),0.15,atol=1e-6)|np.isclose(c(r,'v2_ncc_best'),0.2,atol=1e-6))
print('fingerprint in the old flights (must be 0):',sum(int(lone(A[k][2]).sum()) for k in A))
off=lambda r:np.hypot(c(r,'v2_est_x')-c(r,'shot_x'),c(r,'v2_est_y')-c(r,'shot_y'))
n=w=al=wl=0; rows=[]
for k in B:
    r=B[k][2]; a=c(r,'accepted')>0; l=lone(r); o=off(r); n+=a.sum(); w+=(o[a]>10).sum(); al+=l.sum(); wl+=(o[l]>10).sum()
    for i in np.flatnonzero(a&(o>10)): rows.append((k.split('/')[0],round(float(c(r,'t')[i]),1),round(float(o[i]),1),round(float(c(r,'v2_est_x')[i]-c(r,'shot_x')[i]),1),round(float(c(r,'v2_est_y')[i]-c(r,'shot_y')[i]),1),'second' if l[i] else 'first',int(c(r,'used')[i]),round(float(c(r,'pl')[i]),1)))
print(f'all {n}, wrong {w} = {100*w/n:.3f} %; second way alone {al}, wrong {wl} = {100*wl/al:.3f} %'); [print(' ',x) for x in rows]
def tr(X,f):
    q=[X[k][2] for k in X if f(X[k])]; return 100*sum((c(r,'pl')<15).sum() for r in q)/sum(len(r) for r in q),100*sum((c(r,'pl')<10).sum() for r in q)/sum(len(r) for r in q),100*sum((c(r,'accepted')>0).sum() for r in q)/sum(len(r) for r in q),len(q),sum(len(r) for r in q)
for kind in ('made','real'):
    for g in list(W.AREAS)+['easy','medium','difficult','all']:
        f=lambda v:v[1]==kind and g in (v[0],D[v[0]],'all')
        if any(f(v) for v in A.values()): a,b=tr(A,f),tr(B,f); print(f"{kind} {g}: trusted {a[0]:.1f} -> {b[0]:.1f} ({b[0]-a[0]:+.1f}), under 10 m {a[1]:.1f} -> {b[1]:.1f}, matched {a[2]:.1f} -> {b[2]:.1f}, {a[3]} flights")
f=lambda v:True; a,b=tr(A,f),tr(B,f); print('all 88: %.1f -> %.1f, x%.2f'%(a[0],b[0],b[0]/a[0]))
e=lambda r:np.hypot(c(r,'est_x')-c(r,'true_x'),c(r,'est_y')-c(r,'true_y')); print('haz',sum(int(((c(B[k][2],'pl')<15)&(e(B[k][2])>15)).sum()) for k in B),'mis',sum(int((e(B[k][2])>c(B[k][2],'pl')).sum()) for k in B),'largest trusted error %.1f'%max(e(B[k][2])[c(B[k][2],'pl')<15].max(initial=0) for k in B))
