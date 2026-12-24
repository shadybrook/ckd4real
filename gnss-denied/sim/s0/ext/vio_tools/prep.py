"""Slice -> OpenVINS inputs. Usage: prep.py FIRST LAST STEP OUTDIR [START]"""
import csv,json,sys,os,numpy as np
sys.path[:0]=["/home/user/gd-vel/gnss-denied/sim/s0","/home/user/gd-vel/gnss-denied/px4"]
from geo import ENU_NED,quat_dcm,utm
D="/home/user/ltc/2022-06-10-10-42-22/"; a,b,st=map(int,sys.argv[1:4]); O=sys.argv[4]; os.makedirs(O,exist_ok=True)
C={int(r[0]):int(r[1]) for r in list(csv.reader(open(D+"camera.csv")))[1:]}; I,S=np.load("/home/user/ltc/imu_all.npy"),np.load("/home/user/ltc/ins_all.npy"); T0=1654852777
sec=lambda t:(np.asarray(t,float)-T0*1e6)/1e6
K=[k for k in range(a,b,st) if os.path.exists(D+f"images/{k}.png")]; t0=sec(C[K[0]])-0.0
np.savetxt(O+"/imu.txt",np.column_stack([sec(I[:,0]),I[:,10:13],I[:,7:10]])[sec(I[:,0])>=t0-0.02],fmt="%.9f")
open(O+"/images.txt","w").write("".join(f"{sec(C[k]):.6f} {D}images/{k}.png\n" for k in K))
i=int(np.argmin(abs(sec(S[:,0])-t0))); q=S[i]
R=ENU_NED@quat_dcm(np.array([q[11],q[8],q[9],q[10]]))                        # body -> east north up; quat_dcm takes w x y z
K4=np.array([[R[0,0]-R[1,1]-R[2,2],R[0,1]+R[1,0],R[0,2]+R[2,0],R[2,1]-R[1,2]],[R[0,1]+R[1,0],R[1,1]-R[0,0]-R[2,2],R[1,2]+R[2,1],R[0,2]-R[2,0]],[R[0,2]+R[2,0],R[1,2]+R[2,1],R[2,2]-R[0,0]-R[1,1],R[1,0]-R[0,1]],[R[2,1]-R[1,2],R[0,2]-R[2,0],R[1,0]-R[0,1],np.trace(R)]])/3
u4=np.linalg.eigh(K4)[1][:,-1]; u4=u4 if u4[3]>=0 else -u4; quat,w=u4[:3],u4[3]                 # holds for every attitude (Bar-Itzhack)
print("start",t0,"rotation proper",round(np.linalg.det(R),6),"quaternion against matrix",abs(quat_dcm([w,*quat])-R).max()); assert abs(quat_dcm([w,*quat])-R).max()<1e-9
j=slice(i-12000,i); Q=np.array([ENU_NED@quat_dcm(x) for x in S[j][::20][:,[11,8,9,10]]]); d=np.einsum("nji,njk->nik",Q[:-1],Q[1:]); h=np.diff(sec(S[j][::20,0]))[:,None]; assert np.array_equal(I[j][:,0],S[j][:,0]) and np.diff(S[j][:,0]).max()<=10000
g=np.stack([d[:,2,1]-d[:,1,2],d[:,0,2]-d[:,2,0],d[:,1,0]-d[:,0,1]],1)/2/h; bg=np.median(I[j][:,10:13].reshape(-1,20,3).mean(1)[:-1]-g,axis=0)
v=np.stack([S[j][::20,6],S[j][::20,5],-S[j][::20,7]],1); a=np.diff(v,axis=0)/h; f=np.einsum("nji,nj->ni",(Q[:-1]+Q[1:])/2,a+[0,0,9.8097]); ba=np.median(I[j][:,7:10].reshape(-1,20,3).mean(1)[:-1]-f,axis=0); print("biases from the minute before: gyro",bg,"accel",ba)
np.savetxt(O+"/init.txt",np.concatenate([[sec(q[0])],quat,[w],[0,0,0],[q[6],q[5],-q[7]],bg,ba])[None],fmt="%.9f")       # time, attitude, position, velocity east north up, biases
M=json.load(open(D+"calibration/camera.json")); X=json.load(open(D+"calibration/extrinsics.json")); N_=json.load(open(D+"calibration/imu_noise.json"))
s=open("/home/user/rpng/open_vins/config/rpng_plane/estimator_config.yaml").read().replace('gravity_mag: 9.8065','gravity_mag: 9.8097'); s=s.replace('verbosity: "INFO"','verbosity: "WARNING"').replace("track_frequency: 31.0","track_frequency: 50.0").replace("init_max_features: 50","init_max_features: 200")+"\nfi_max_dist: 3000.0\n"; open(O+"/estimator_config.yaml","w").write(s)
row=lambda A:"".join("    - ["+", ".join(repr(float(x)) for x in r)+"]\n" for r in A)
u=open("/home/user/rpng/open_vins/config/euroc_mav/kalibr_imu_chain.yaml").read().split("\n"); n=[]
for l in u:
    for key in N_:
        if l.strip().startswith(key): l=f"  {key}: {N_[key]!r}"
    n.append(l)
open(O+"/kalibr_imu_chain.yaml","w").write("\n".join(n))
open(O+"/kalibr_imucam_chain.yaml","w").write("%YAML:1.0\n\ncam0:\n  T_imu_cam:\n"+row(X["T_bc"])+f"  cam_overlaps: []\n  camera_model: pinhole\n  distortion_coeffs: {M['dist']}\n  distortion_model: radtan\n  intrinsics: [{M['K'][0][0]}, {M['K'][1][1]}, {M['K'][0][2]}, {M['K'][1][2]}]\n  resolution: [{M['width']}, {M['height']}]\n  rostopic: /cam0\n")
print(len(K),"pictures;",open(O+"/init.txt").read())
