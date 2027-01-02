# share of cameras whose jitter is beyond the reach of the optimiser, L3 and L4 (same reach as reach_check.py); only reads the inputs, no score
import numpy as np, os, glob, re
B=os.path.expanduser("~/wp4v4p/outputs/")
def load(s,name):
    for p in (f"{B}{s}/runs/{name}/delivery/cameras_final.npz",):
        if os.path.exists(p): return np.asarray(np.load(p,allow_pickle=True)["c2w_metric_cv"],float)[:,:3]
def ang(A,C):
    R=np.einsum("nji,njk->nik",A[:,:,:3],C[:,:,:3]); return np.degrees(np.arccos(np.clip((np.trace(R,axis1=1,axis2=2)-1)/2,-1,1)))
reach=dict(fr1=(2.88,6.5),fr3=(3.12,14.7))
for s in ("fr1","fr3"):
    names=sorted({re.sub(r"_k\d_frozen$","",os.path.basename(d)) for d in glob.glob(f"{B}{s}/runs/{s}_pose_*_k4_frozen")})
    for n in names:
        N=[];W=[];ks=""
        for k in (4,5,6):
            F=load(s,f"{n}_k{k}_frozen"); G=load(s,f"{s}_clean_k{k}_frozen")
            if F is None or G is None: continue
            ks+=str(k); N.append(ang(F,G)); W.append(100*np.linalg.norm(G[:,:,3]-F[:,:,3],axis=1))
        if not N: print(n,"no file"); continue
        N,W=map(np.concatenate,(N,W)); print("%-46s seeds %-3s rot RMSE %5.2f max %5.2f beyond %4.1f %%   centre RMSE %5.2f max %5.2f beyond %4.1f %%"%(n,ks,np.sqrt(np.mean(N**2)),N.max(),100*np.mean(N>reach[s][0]),np.sqrt(np.mean(W**2)),W.max(),100*np.mean(W>reach[s][1])))
