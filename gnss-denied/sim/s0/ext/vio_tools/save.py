import sys,csv,numpy as np, judge as J
run,first=sys.argv[1],int(sys.argv[2]); t,P,V,_,_,v,h=J.series(run+"/out.txt"); _,_,W,*_=J.series(run+"/out.txt",velocity=True); u=((v[:,24]+v[:,25])>0)[20:].mean(); assert u>.95 and len(t)>3500,(u,len(t))
B=np.array([[float(x) for x in r] for r in list(csv.reader(open("/home/user/ltc/2022-06-10-10-42-22/meta/image_bounding_boxes.csv")))[1:][::50]]); q=(B[:,0]>=first)&(B[:,0]<first+18000); w=(np.hypot(B[:,1]-B[:,3],B[:,2]-B[:,4])+np.hypot(B[:,7]-B[:,5],B[:,8]-B[:,6]))/2*1321.4/1600
i=np.interp(t,J.ts,np.arange(len(J.ts))).round().astype(int); yaw=np.pi/2-np.asarray(J.S[i,14])          # clockwise from north -> mathematical
c=lambda z:np.stack([z.real,z.imag],1).astype(np.float32); O="/home/user/gd-vel/gnss-denied/results/ext/vio/"; import os; os.makedirs(O,exist_ok=True)
np.savez_compressed(O+f"{first}.npz",t=t,true=c(P),vio=c(V),vel=c(W),yaw=yaw.astype(np.float32),agl=np.median(w[q])); print(first,"height above ground",np.median(w[q]).round(0),"track minus yaw, deg, median",np.degrees(np.median(np.angle(np.exp(1j*(np.angle(np.diff(P))-yaw[1:]))))).round(1))
