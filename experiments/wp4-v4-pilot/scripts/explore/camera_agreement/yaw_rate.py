# post hoc, stored poses only.  What is left of the yaw drift at L5 in Method B: an error of the rate, which adds up along the path?
import numpy as np, sys; sys.path.insert(0,"/mnt/f/ETH/Vision Algorithm/scripts-and-results/experiments/wp4-v4-pilot/scripts/explore/camera_agreement"); import agree_px as Q
def log(R):
    c=np.clip((np.trace(R,axis1=1,axis2=2)-1)/2,-1,1); a=np.arccos(c); v=np.stack([R[:,2,1]-R[:,1,2],R[:,0,2]-R[:,2,0],R[:,1,0]-R[:,0,1]],1); return np.degrees(v*np.where(a<1e-7,.5,a/(2*np.sin(np.maximum(a,1e-9))))[:,None])
for s,name in (("fr1","desk"),("fr3","office")):
    G=Q.load(s,s+"_clean_k4_frozen")[0]; L=np.r_[0,np.cumsum(np.linalg.norm(np.diff(G[:,:,3],axis=0),axis=1))]
    print(name,"path over the training images %.1f m"%L[-1])
    for m in ("frozen","b6"):
        for k in (4,5,6):
            E=Q.load(s,"%s_%s_k%d_%s"%(s,Q.L[s]["yaw5"],k,m))
            if E is None: print("  none",m,k); continue
            E=E[0]; r=log(np.einsum("nij,nkj->nik",E[:,:,:3],G[:,:,:3]))          # in the world frame
            rate=(L[:,None]*r).sum(0)/(L**2).sum(); left=r-L[:,None]*rate; c=np.linalg.norm(E[:,:,3]-G[:,:,3],axis=1)*100
            print("  %-7s k%d  rate %.4f deg/m (axis %s)  rotation error rms %.3f deg, at the end %.3f, not explained by a rate %.3f | centre rms %.2f cm, at the end %.2f"%(m,k,np.linalg.norm(rate),np.round(rate/np.linalg.norm(rate),2),np.sqrt((r**2).sum(1).mean()),np.linalg.norm(r[-1]),np.sqrt((left**2).sum(1).mean()),np.sqrt((c**2).mean()),c[-1]))
