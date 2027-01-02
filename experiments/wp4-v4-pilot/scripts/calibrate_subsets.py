"""How much do the calibration constants for the desk depend on WHICH 1500 loops of fr1_rpy and fr1_xyz are drawn?
Errors of ALL kept loops once, subsets drawn from them afterwards.  Draw 0 must give the archive.   calibrate_subsets.py <bundle> <archive json> <out.npz>"""
import sys; AR,OUT=(sys.argv+[None]*4)[2:4]; sys.path.insert(0,".")
import numpy as np, json, math, time
from multiprocessing import get_context
import drift_law_calibrate as C
N="fr1_360 fr1_desk2 fr1_floor fr1_plant fr1_room fr1_rpy fr1_teddy fr1_xyz".split()
def one(n):
    import drift_law as DL, real_errors as RE
    C.RO.half_turns(); G,_=C.RO.load(C.RO.folder(C.W0/"odometry",n)); _,l=C.RT.measured(n,4)
    L=[q for q,s in zip(l,C.RT.shares(n,4,l)) if s>RE.MAJORITY]; gap,_=C.RT.measured(n,4,True); im=DL.Images(G,gap,L,{})
    return n,[np.asarray(q[:len(L)]) for q in im.compare(G)],np.asarray(DL.view(im.Zi))[:len(L)],[(i,j) for i,j,_ in L]
if __name__=="__main__":
    t=time.time(); R={}
    with get_context("spawn").Pool(6) as p:
        for r in p.imap_unordered(one,N): R[r[0]]=r[1:]; print(r[0],len(r[2]),"%.0f s"%(time.time()-t),flush=True)
    np.savez_compressed(OUT,**{n+"_"+k:a for n,(e,w,ij) in R.items() for k,a in (("cm2",e[0]),("deg2",e[1]),("view",w),("pairs",np.array(ij)))})
    def f(sd,cap=1500):
        X=[]
        for n in N:
            e,w,_=R[n]; m=len(w); k=np.arange(m) if m<=cap else np.sort(np.random.default_rng(sd).choice(m,cap,replace=False)); X.append({"name":n,"loops":[q[k] for q in e],"view":w[k]})
        return C.law(X)
    v=lambda L:np.sqrt([L["cm"]["still"],*L["cm"]["view"],L["deg"]["still"],L["deg"]["view"][1]])
    a=v(json.load(open(AR))["desk"]); b=v(f(0)); print("columns: still cm, per translation, cm per deg, still deg, deg per deg\narchive",a.round(4),"\ndraw 0 ",b.round(4),"largest relative difference %.1e"%np.abs(b/a-1).max(),flush=True)
    S=np.array([100*(v(f(sd))/a-1) for sd in range(1,13)]); print("12 other draws of 1500, change in %: smallest",S.min(0).round(1),"largest",S.max(0).round(1),flush=True)
    print("no limit, all kept loops, change in %:",(100*(v(f(0,10**9))/a-1)).round(1),flush=True)
