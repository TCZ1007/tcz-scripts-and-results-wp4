# post hoc, reads stored poses only, no training, no rendering.  How far do the views of each method stand from the reference, in px (median shift of the scene points in a training view, F5),
#   as scored | after one rigid motion of the whole trajectory | after one rigid motion and one constant rotation of the camera (both fitted to the reference, align_score.fit, for every method alike)
import sys, json, warnings; warnings.filterwarnings("ignore"); from pathlib import Path
REPO=Path("/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot"); sys.path.insert(0,str(REPO/"scripts/explore")); sys.path.insert(0,str(REPO/"scripts")); BUNDLE=sys.argv[1]; HERE=Path(sys.argv[2]); ONE=(sys.argv[3],int(sys.argv[4])); sys.argv=["x",BUNDLE]
src=open(HERE/"px.py",encoding="utf8").read().split('print("median displacement')[0]; exec(src)
import orb_levels as OL; from robust3dgs.v4p import ext_place as EP
OP,PS,AS,DL,NONE=OL.OP,OL.PS,OL.AS,OL.DL,OL.NONE; PK=OL.PK
C.update({"mix4":("pose_rot_1p8deg__pose_trans_1p74cm","pose_rot_1p04deg__pose_trans_2p93cm")})
laws={r["run"]:(r["law"] or NONE,r["measured_again"]) for f in ("sixth_version_main.json","sixth_version_lower.json") for r in json.loads((REPO/"outputs/diagnostics"/f).read_text())}
ORDER=["clean","rot4","trans4","mix4","rot5","trans5","mix5","yaw4","yaw5","dtr4","dtr5"]; out=[]
for i,(s,name) in enumerate((("fr1","desk"),("fr3","office"))):
    if s!=ONE[0]: continue
    G,X,Z,K=D[s]; g4=PS.load(s,"clean"); assert np.abs(g4-G).max()<1e-4; tt=np.asarray(np.load(PK/s/("%s_clean"%s)/"train/X.npz",allow_pickle=False)["timestamps"],np.float64); I=np.tile(np.eye(4),(len(G),1,1)); ref=lambda Q: disp(inv(G)@Q,I,X,Z,K)[0]
    k=ONE[1]; run="%s_clean_k%d_ext"%(s,k); P,_=AS.trained_poses(PK/s/run/"train"); rec=json.loads((W/"outputs"/s/"traj"/run/"solve_record.json").read_text()); T0=np.array(rec["placement"]["T_fit"])
    raw=EP.read_tum([q for q in W.glob("outputs/**/CameraTrajectory.txt") if EP.PR.sha256_file(q)==rec["external_trajectory_sha256"]][0]); m=EP.at_frames(*raw,tt)[1]; f=int(np.flatnonzero(m)[0])
    for c in ORDER:
        n=OL.cell(c,s,k); d=[q for q in (n,n.rsplit("_k",1)[0]) if (PK/s/q/"train/X.npz").exists()][0]; Xi=g4 if c=="clean" else np.load(PK/s/d/"train/X.npz",allow_pickle=False)["X"].astype(float)
        law,again=laws.get(n,(NONE,False)); alls=np.array(EP.place(Xi,tt,*raw)[1]["T_fit"])@np.linalg.inv(T0); TT=Xi[f]@np.linalg.inv(P[f]) if again else OP.weighted(P[m],Xi[m],law,alls)[0]
        poses={"ORB-SLAM3":TT@P}
        for lab,suff in (("Exposure Only",("frozen",)),("L+Depth+E",("nfL_depth_e",)),("Method B",("b6","e1h","e1s","frozen"))):
            for q in suff:
                r=load(s,"%s_%s_k%d_%s"%(s,C[c][i],k,q))
                if r: poses[lab]=r[0]; break
        for lab,Q in poses.items():
            A,_=AS.fit(Q,G,False); A2,B2=AS.fit(Q,G,True); t=np.degrees(np.arccos(np.clip((np.trace(B2[:3,:3])-1)/2,-1,1)))
            out.append(dict(scene=name,cond=c,seed=k,method=lab,ref=ref(Q),rigid=ref(A@Q),tilt=ref(A2@Q@B2),deg=t,err=OL.rms(Q,G),err_tilt=OL.rms(A2@Q@B2,G)))
json.dump(out,open(HERE/("tilt_px_%s_%d.json"%ONE),"w")); print(len(out),"rows")
