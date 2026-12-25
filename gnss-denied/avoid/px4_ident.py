"""How PX4 goes, turns and stops: python px4_ident.py SEED OUT.json [PARAM=VALUE ...]"""
import sys
import json, numpy as np, px4_fly as p
seed=int(sys.argv[1]); extra=dict(q.split("=") for q in sys.argv[3:]); d=p.Drone(extra,0,seed); out=[]
try:
    d.up()
    for v in (2.0,4.0,6.0,8.0):
        ok=d.settle(5.0); h=d.q[:,0].copy(); f=d.new[-1][2][:,0]*(1,1,0); f/=np.linalg.norm(f); g=np.array([-f[1],f[0],0])
        for name,cmd,sec in (("go",(v,0,0),5),("turn",(v*.5,v*.866,0),3),("stop",(0,0,0),4)):
            d.new=d.new[-1:]; est=[]; t0=d.t
            d.run(sec,lambda t:(d.go(np.array(cmd,float),0.0),est.append((t-t0,*d.v)),None)[2]); out.append(dict(v=v,what=name,ok=bool(ok),wind=d.wind,bias=d.bias.tolist(),cmd=cmd,true=[(q[0]-t0,*(float(q[1]@a) for a in (f,g)),float(q[1][2]),*(float(q[3]@a) for a in (f,g)),float(q[3][2])) for q in d.new],est=[[float(x) for x in e] for e in est]))
finally: d.close()
json.dump(out,open(sys.argv[2],"w"))
