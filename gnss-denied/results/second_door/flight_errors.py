"""How much of "match minus truth" at the Phalodi place comes from the errors the simulated drone was given (tilt, heading, height)? The stored flight 322470 is flown again, picture poses kept. Result: MAPS_APART.md. Usage, in sim/s0: python ../../results/second_door/flight_errors.py OUT.npz"""
import sys,json,tempfile; from pathlib import Path
H=Path(__file__).resolve().parent; sys.path[:0]=[str(H),str(H.parents[1]/'sim'/'s0')]
import maps_apart as M, numpy as np, math
R,W=M.R,M.W; import attitude
def cap(a):
    name,k=a[0],a[1]
    if name!='phalodi0r053416x054824_map_cam1_H100a': return dict(name=name,k=k),np.zeros((1,2)),np.array([''])
    site=R.GauntletSite(name); C=[]; T=[]; rf=R.realism.render_frame; fx=R.chain.FrontEnd.fix
    def render(tex,dem,cam,c0,r0,**q): T.append((c0.copy(),r0.copy())); return rf(tex,dem,cam,c0,r0,**q)
    def fix(self,img,c,r): C.append((c.copy(),r.copy())); return fx(self,img,c,r)
    R.realism.render_frame=render; R.chain.FrontEnd.fix=fix; w,rows,z=R.fly(a); O=[]
    for (c0,r0),(c,r) in zip(T,C):
        p=c[:2]+attitude.ground(c0,r0,site.world_dem)[0]-attitude.ground(c,r,site.map_dem)[0]; tilt=math.degrees(math.acos(min(1,abs(r0[2,2])))); O.append((*(p-c0[:2]),tilt))
    np.savez(sys.argv[1],rows=rows,O=np.array(O)); return w,rows,z
if __name__=='__main__':
    W.AREAS[:]=['phalodi']
    with tempfile.TemporaryDirectory() as d:
        d=Path(d); (d/'pairs.json').write_text(json.dumps([r for r in json.loads((W.OUT/'pairs.json').read_text()) if r['side']==4 and r['area']=='phalodi' and [x[9:15] for x in r['dates']]==['053416','054824']][:1])); W.OUT,W.one,R.SECOND=d,cap,2; W.fly(4)
