"""Counts the repair flights (results/mission/trial/refused) for the marks R1 to R4 in results/mission/WEATHER_TRIAL.md. Run from gnss-denied/: python mission/judge_refused.py"""
import numpy as np,glob,json
D='results/mission/trial/refused/'
land={}
for p in sorted(glob.glob(D+'*.npz')):
    n=p.split('/')[-1][:-4]; z=np.load(p); j=json.load(open(p[:-4]+'.json')); t=z['t']; pl=z['pl']; tr=pl<15
    us=np.hypot(z['est_x']-z['true_x'],z['est_y']-z['true_y']); px=np.hypot(z['px4_x']-z['true_x'],z['px4_y']-z['true_y']); ap=np.hypot(z['px4_x']-z['est_x'],z['px4_y']-z['est_y'])
    bad=tr&(ap>=10); run=best=0; st=None; runs=[]
    for i in range(len(t)):
        if bad[i]:
            st=t[i] if st is None else st; last=t[i]
        elif st is not None: runs.append((round(st,1),round(last-st,1))); st=None
    if st is not None: runs.append((round(st,1),round(last-st,1)))
    runs=[r for r in runs if r[1]>=5]
    ev={}
    for e in j['events']: ev.setdefault(e[1],e[0])
    dsc=next((e[0] for e in j['events'] if 'land' in e[1] and 'phase' in e[1] or 'descent' in e[1]),None)
    L=[json.loads(l) for l in open(D+n+'.log.jsonl')]; ds=next((e['t'] for e in L if e['what']=='descent'),None)
    res=[]
    for (tt,apart) in j['resets']:
        i=np.searchsorted(t,tt); k=np.searchsorted(t,tt+10); k=min(k,len(t)-1); res.append(f"at {tt:.0f}s apart {apart:.1f}: our err {us[i]:.1f}, PX4 before {px[max(i-2,0)]:.1f} after10s {px[k]:.1f}")
    tr120=None if ds is None else bool((tr[(t>ds-120)&(t<=ds)]).any()); s120=None if ds is None else round(0.5*0+float((tr[(t>ds-120)&(t<=ds)]).mean()),2)
    off=j['landing']['off_m'] if j.get('landing') else np.nan; land[n]=off
    print(n,j['outcome'][:30],'haz',j['all']['hazardous'],'mis',j['all']['misleading'],'trust',round(j['all']['trusted']*100,1),'land',round(off,1),'desc',ds,'tr120',tr120,s120,'longruns',runs,'px max',round(np.nanmax(px),1)); [print('     reset',r) for r in res]
for l in ('as_is','set'):
    v=[land[k] for k in land if l in k]; print(l,np.round(v,1),'mean of flown',round(np.nanmean(v),2))
pairs=[s for s in ('VER-2_%s_51','VER-4_%s_52','VER-2_%s_53','VER-4_%s_54','VER-2_%s_55','VER-4_%s_56')]
q=[(land[s%'as_is'],land[s%'set']) for s in pairs]; q=np.array([a for a in q if np.isfinite(a).all()]); print('pairs both flown',len(q),q.mean(0).round(2))
