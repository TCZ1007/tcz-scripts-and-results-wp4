# post hoc, reads the reference poses only to explain.  Two displacements in pixels: between neighbouring training views (consistency, decides sharpness)
# and in a view at the reference pose (placement in the robot frame, what the score at reference poses sees).
import json, numpy as np, cv2, sys; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
W=Path.home()/"wp4v4p"; O=W/"outputs"; key=lambda n:"/".join(str(n).split("/")[-2:]); inv=np.linalg.inv
C={"clean":("clean","clean"),"rot5":("pose_rot_7p34deg","pose_rot_4p44deg"),"trans5":("pose_trans_7p46cm","pose_trans_12p6cm"),"mix5":("pose_rot_7p34deg__pose_trans_7p46cm","pose_rot_4p44deg__pose_trans_12p6cm"),
   "rot4":("pose_rot_1p8deg","pose_rot_1p04deg"),"trans4":("pose_trans_1p74cm","pose_trans_2p93cm"),"yaw4":("drift_yaw_0p165degpm","drift_yaw_0p0981degpm"),"yaw5":("drift_yaw_0p683degpm","drift_yaw_0p406degpm"),"dtr4":("drift_trans_1p98cm","drift_trans_3p25cm"),"dtr5":("drift_trans_8p37cm","drift_trans_13p6cm")}
def load(s,r):
    p=O/s/"runs"/r/"delivery/cameras_final.npz"
    if not p.exists(): return None
    z=np.load(p,allow_pickle=False); n=[key(x) for x in z["names"]]; o=np.argsort(n); return z["c2w_metric_cv"].astype(float)[o],[n[i] for i in o]
D={}
for s in ("fr1","fr3"):
    t=json.load(open(W/"data/pkg"/s/(s+"_clean")/"train/transforms.json")); K=[t["fl_x"],t["fl_y"],t["cx"],t["cy"]]
    G,names=load(s,s+"_clean_k4_frozen"); base=W/"data/pkg"/s/(s+"_clean")/"train"
    dep={key(f["file_path"]):(base/f["depth_file_path"]).resolve() for f in t["frames"]}
    u,v=np.meshgrid(np.arange(20,640,40),np.arange(20,480,40)); u,v=u.ravel(),v.ravel()
    with ThreadPoolExecutor(8) as ex: Z=np.array(list(ex.map(lambda n:cv2.imread(str(dep[n]),-1)[v,u]/5000.0,names)))
    X=np.stack([(u-K[2])/K[0]*Z,(v-K[3])/K[1]*Z,Z],-1); D[s]=(G,X,Z,K); print(s,"focal %.0f px, median depth %.2f m"%(K[0],np.median(Z[Z>.3])))
def disp(A,B,x,Zx,K):
    def pr(T): y=np.einsum("nij,nmj->nmi",T[:,:3,:3],x)+T[:,None,:3,3]; return y[...,:2]/np.maximum(y[...,2:],.05)*np.array(K[:2]),y[...,2]
    a,za=pr(A); b,zb=pr(B); R=B.copy(); R[:,:3,:3]=A[:,:3,:3]; T=B.copy(); T[:,:3,3]=A[:,:3,3]
    ok=(Zx>.3)&(za>.2)&(zb>.2)&(np.abs(b)<400).all(-1); f=lambda q:float(np.median(np.linalg.norm(q-b,axis=-1)[ok])); return f(a),f(pr(R)[0]),f(pr(T)[0])
def both(P,G,X,Z,K):
    I=np.tile(np.eye(4),(len(G),1,1)); r=[]
    for g in (1,10): r.append(disp(inv(P[g:])@P[:-g],inv(G[g:])@G[:-g],X[:-g],Z[:-g],K))
    r.append(disp(inv(G)@P,I,X,Z,K)); return r
print("median displacement of a scene point, px (medians over the seeds): together | rotation error alone | translation error alone")
for c in C:
    for i,s in enumerate(("fr1","fr3")):
        G,X,Z,K=D[s]
        for m,suff in (("input",("frozen",)),("A L+D+E",("nfL_depth_e",)),("B",("b6","e1h","e1s")),("ORB3 old pl.",("ext",))):
            v=[]
            for k in (4,5,6):
                P=None
                for q in suff: P=P or load(s,"%s_%s_k%d_%s"%(s,C[c][i],k,q))
                if P: v.append(both(P[0],G,X,Z,K))
            if v:
                r=np.median(np.array(v),0); print("%-6s %-4s %-12s n=%d  next frame %5.1f | %5.1f | %5.1f    10 frames later %5.1f | %5.1f | %5.1f    at the reference pose %5.1f | %5.1f | %5.1f"%((c,s,m,len(v))+tuple(r.ravel())))
