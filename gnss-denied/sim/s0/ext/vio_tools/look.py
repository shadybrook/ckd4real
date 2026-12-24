import sys,numpy as np, judge as J
sys.path[:0]=["/home/user/gd-vel/gnss-denied/px4"]
from geo import ENU_NED,quat_dcm
t,P,V,r,m,v,h=J.series(sys.argv[1],float(sys.argv[2]) if len(sys.argv)>2 else 5.0)
i=np.searchsorted(J.ts,t); S=J.S
print(" t    head  scale  h-err  v-err(e n u)      tilt err deg   bg-bg0 (1e-3)      ba-ba0        dt ms slam msckf  sigma pos")
for k in range(0,len(t)-m,max(1,len(t)//24)):
    R=ENU_NED@quat_dcm(np.asarray(S[i[k],[11,8,9,10]])); Q=quat_dcm(v[k,[7,4,5,6]]); D=Q@R.T; tv=np.array([S[i[k],6],S[i[k],5],-S[i[k],7]])
    print(f"{t[k]-t[0]:4.0f} {np.degrees(np.angle(r[k])):6.2f} {100*(abs(r[k])-1):6.2f} {v[k,3]-v[0,3]-h[k]+h[0]:6.1f}  {(v[k,8:11]-tv).round(2)}  {np.degrees([D[2,1],D[0,2],D[1,0]]).round(2)}  {(1e3*(v[k,11:14]-v[0,11:14])).round(2)} {(v[k,14:17]-v[0,14:17]).round(3)} {1e3*v[k,23]:.1f} {v[k,24]:.0f} {v[k,25]:.0f} {np.sqrt(v[k,20]):.1f}")
