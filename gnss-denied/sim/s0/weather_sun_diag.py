"""After the low-sun flights: trusted time per photo pair and side of the day, and whether the model's shadows are really in the photo at the photo's own sun. Usage: python weather_sun_diag.py > ../../results/weather/sun_diag.txt"""
import json, collections, numpy as np
R=json.load(open('../../results/weather/sun.json')); tw={(r['name'],r['k']):r for r in R if r['level']=='clear'}
A=collections.defaultdict(lambda:[0,0,0,0,0])
for r in R:
    if r['level']=='clear': continue
    n=r['name'].split('_'); side=r['draws']['sun']['side']; c=tw[r['name'],r['k']]
    a=A[n[1]+'>'+n[2],side,r['level']]; s=r['score']['main']; t=c['score']['main']
    for i,v in enumerate((s['available'],t['available'],r['fixes'],c['fixes'],s['frames'])): a[i]+=v
for k in sorted(A): a=A[k]; print(*k,'avail %.0f%% (clear %.0f%%)  accepted %d (clear %d)'%(100*a[0]/a[4],100*a[1]/a[4],a[2],a[3]))
import weather_sun as W, sites, india
print('shadow test: photo brightness, predicted shadow / lit ground beside it (things left out), own sun vs same sun from opposite side')
for b in W.india.SITES['veraval'].get('blocks', ['VER-1','VER-2','VER-3','VER-4']):
    if b not in ('VER-1','VER-2','VER-3','VER-4'): continue
    jobs,_=india.build('veraval',b,100)
    for j in (jobs[0],jobs[4]):
        s=sites.GauntletSite(j[0]); t=s.world_tex; H,i=W.standing(t.data,t.res,np.random.default_rng([W.SEED,j[1]])); az,el=W.setting(j[1],45)['photo_sun']; o=[]
        for d in (0,180,90,270):
            L=W.lit(H,t.res,(az+d)%360,el); sh=(L<.5)&(H==0); g=(L>.9)&(H==0); o.append(np.median(t.data[sh])/np.median(t.data[g]))
        print(j[0],'sun az %.0f el %.0f'%(az,el),'own %.2f opposite %.2f sides %.2f %.2f'%tuple(o),'model wants %.2f'%(1-W.direct(el)),'share %.2f'%i['crowns_and_hedges_share'])
