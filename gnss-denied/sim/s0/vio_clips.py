"""Workbench for vio.py: speed error, what the filter says of it, and losses on the clips of vio_clips_render.py, at 4 and 10 pictures a second. Truth is used for scoring and for the simulated sensors only. Usage: CLIPS=folder python vio_clips.py"""
import sys,glob,math,numpy as np,cv2; sys.path.insert(0,'.')
import india_live as L, imu, vio, india, sites, frontend
from pathlib import Path
from multiprocessing import Pool
S=__import__('os').environ['CLIPS']+'/'; R=L.R
def run(a):
    f,hz=a; cv2.setNumThreads(1); lv,name=f.split('/')[-1][:-4].split('_',1); sites.SITES_DIR=frontend.SITES_DIR=Path(S)/'work/sites'; site=R.GauntletSite(name); z=np.load(f[:-4]+'.npz'); I=np.load(f,mmap_mode='r'); k=int(z['k']); q=L.draw(lv,k)
    p=L.H.height.follow_terrain(india.run_random(np.random.default_rng([R.gauntlet.BASE_SEED,k]),0.0),site.world_dem,100.0); loop=R.realism.WeatherLoop(p,dict(R.realism.SPEC,**{x:v for x,v in q.items() if x in R.PICTURE}),k)
    class Sh:
        _state=lambda s,x: loop._state(x+z['ts'][0])
    t,P,V,RR,tu,pu=imu.perfect(Sh(),19.9); g=np.random.default_rng([3,k]); a,b=imu.measured(tu,pu,q['turn_deg_min'],g); s=vio.START
    m=vio.Motion(R.Camera(),P[0]+[0,0,1.5],V[0]+g.normal(0,s['vel'],3),R.rot_z(0)@RR[0]@R.rot_x(g.normal(0,.0087))@R.rot_y(g.normal(0,.0087))); out=[]; every=20//hz
    for i in range(1990):
        if i%5==0:
            n=i//5
            if n%10==0: m.height(P[i,2]+1.5+g.normal(0,.3))
            if n%every==0:
                px,py=m.p[:2]; m.picture(np.array(I[n]),lambda x,y: site.map_dem.sample(np.asarray(px+x,np.float32),np.asarray(py+y,np.float32))); out.append((i/100,*(m.p-P[i])[:2],*(m.v-V[i])[:2],m.sigma(),m.lost,*m.log[-1][:2]) if m.log else (0,)*9)
        m.imu(a[i],b[i],.01)
    return lv,hz,np.array(out,float),m.delay,q['delay_ms']
if __name__ == '__main__':
    fs=sorted(glob.glob(S+'pics/*.npy'))
    with Pool(3) as p: Q=p.map(run,[(f,h) for f in fs for h in(4,10)],chunksize=1)
    for lv,hz,o,d,dt in Q:
        e=np.hypot(o[:,3],o[:,4]); l=o[:,6]>0; h=o[:,0]>3; nees=(e/o[:,5])**2/2
        print(f"{lv:8s}{hz:3d} Hz speed err p50/95/max {np.percentile(e[h],50):.2f} {np.percentile(e[h],95):.2f} {e[h].max():.2f}  sigma {np.median(o[h,5]):.2f}  err/sigma p95 {np.percentile((e/o[:,5])[h],95):.1f} lost {100*l.mean():.0f} % answers {100*o[1:,7].mean():.0f} % taken {100*o[1:,8].mean():.0f} % end off {np.hypot(*o[-1,1:3]):.1f} m, not-lost max {np.max(e[h&~l],initial=0):.2f} delay {1000*d:.0f}/{dt:.0f} ms")
