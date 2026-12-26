"""A finding outside this folder, shown and not repaired: repeats.Ground.stable counts rows from the north edge, but the photo px4/chain.second_way
gives it (GauntletSite.map_tex) has row 0 at the south edge. So the second way on maps without older photos is opened or shut by the look of the
place mirrored north to south. Usage: python check_mirror.py"""
import reader  # noqa: F401
import numpy as np
import repeats
from sites import GauntletSite
s=GauntletSite('garden_city'); g=repeats.Ground(s.map_tex); n=134; H=s.map_tex.data.shape[0]
seen=[]; real=g.map.likeness; g.map.likeness=lambda u,v,k:(seen.append((u,v)),(0,0,0))[1]
x,y=300.0,200.0; g.stable(x,y,40.2); u,v=seen[0]
print('patch centre asked: x,y =',x,y,'-> rows used centre at y =',(v+67)*s.res,'(array row 0 is the south edge in Layer)')
R=np.random.default_rng(0); a=[];b=[]
g.map.likeness=real
for _ in range(40):
    x,y=R.uniform(260,740,2); k=134; u=int(round(x/.6-67)); good=int(round(y/.6-67)); used=int(round(H-y/.6-67))
    a.append(real(u,good,k)[0]<repeats.LIMIT); b.append(real(u,used,k)[0]<repeats.LIMIT)
print('answers differ at',sum(p!=q for p,q in zip(a,b)),'of 40; open at right place',sum(a),'at mirrored',sum(b))
