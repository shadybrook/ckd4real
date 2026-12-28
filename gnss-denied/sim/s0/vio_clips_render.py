"""Workbench for vio.py: draws 20 s clips at 20 pictures a second (4 weathers, VER-2 and VER-4) into the folder CLIPS, outside the repository. Usage: CLIPS=folder python vio_clips_render.py, then vio_clips.py"""
import sys,time,math,numpy as np; sys.path.insert(0,'.')
import india_live as L, india, sites, frontend, cv2, imu
from multiprocessing import Pool
R=L.R; H=L.H; S=__import__('os').environ['CLIPS']+'/'
from pathlib import Path
H.WORK=Path(S)/'work'; sites.SITES_DIR=frontend.SITES_DIR=H.WORK/"sites"; india.SITES.update(H.SETS["dev"])
def job(a):
    level,(name,k,_,i),SEC=a; cv2.setNumThreads(1); re=R.realism; site=R.GauntletSite(name); cam=R.Camera(); q=L.draw(level,k); p=H.height.follow_terrain(india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED,k]),0.0),site.world_dem,100.0); spec=dict(re.SPEC,**{x:v for x,v in q.items() if x in R.PICTURE}); clear=spec['visibility_km']; loop=re.WeatherLoop(p,spec,k); T=min(loop.period_s,300.); re._now.clear(); re._now.update(spec=spec,k=k,log=[],loop=loop); rng=np.random.default_rng([5,k]); b=q.get('bank'); t0=b['at']*T+b['ramp']-8 if b else 40.; t0=math.floor(t0*2)/2
    ts=t0+np.arange(int(SEC*20))/20; I=np.zeros((len(ts),480,640),np.uint8)
    for n,x in enumerate(ts):
        shot=x-q['delay_ms']/1000+rng.normal(0,.002); c,_,r=loop.state(shot); spec['visibility_km']=L.sight(q,x,T,clear); I[n]=np.clip(re.render_frame(site.world_tex,site.world_dem,cam,c,r,rng=rng,step_m=R.REAL_RAY_STEP_M)[0]*(255 if re._now['spec']['jpeg_quality'] is None else 1),0,255)
    np.save(f'{S}pics/{level}_{name}.npy',I); np.savez(f'{S}pics/{level}_{name}.npz',ts=ts,k=k,P=np.array([loop._state(x)[0] for x in ts]),R=np.array([loop._state(x)[2] for x in ts]),V=np.array([loop._state(x)[1] for x in ts]))
    return level,name,I.mean()
if __name__ == '__main__':
    Path(S+'pics').mkdir(exist_ok=True); J=[H.build('veraval',b,100)[0][j] for b,j in(('VER-2',0),('VER-4',1))]
    t=time.time()
    with Pool(4) as p:
        for x in p.imap_unordered(job,[(l,j,20) for l in('day','monsoon','winter','dusk') for j in J],chunksize=1): print(*x,round(time.time()-t),flush=True)
