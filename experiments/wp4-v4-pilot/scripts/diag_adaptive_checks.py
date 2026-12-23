#!/usr/bin/env python3
"""Exploration only (post hoc: designed after the result of rule 23.22 was read, on the same recordings): can the fixed limits of Method B (jitter ratio 4,
0.5 deg, 1.40 cm, 10 loops) be replaced by a check that every recording makes on its own training images?  Nothing here reads a reference pose.
A correction is accepted only if it makes measurements that it did not use agree clearly better:
  jitter   correction from neighbouring frames only (split prior, the same as in Method B), judged by the loops, which it never uses; rotation and
           position are judged separately and a smooth drift is removed from both sides first
  drift    fitted on nine of ten blocks of time, judged by the loops that touch the block left out (median over the half that the correction moves most)
The numbers are improvements of the median disagreement (0.25 = 25 % smaller).  Limits tried afterwards: jitter 25 %, drift 10 %; fewer than 10 loops: input kept.
The corrections themselves are not changed, so the same decision gives the same poses.
Inputs: the solved conditions of desk and office (seeds k4 to k6) and the recordings of rule 23.22 that have loops.
    python -I diag_adaptive_checks.py <bundle> <part> <parts> <seed>   > part.jsonl     (run in ~/wp4v4p/thr_new; about 1.5 s per input on one core)
Summary: diag_adaptive_checks_summary.py"""
import sys, json, math, os, glob
sys.path[:0]=[sys.argv[1]+"/Towards_Robuster_3DGS",sys.argv[1]+"/wp2gen",sys.argv[1]]; sys.dont_write_bytecode=True
import numpy as np
from robust3dgs.v4p import backend as BE, fastpg as F, drift_t as DT, splitprior as SP
import v2_pert as VP
H=os.path.expanduser("~/wp4v4p/"); B=10; SIG=F.EDGE_SIGMA
def nm(Zi,Y,I,J): Q=Zi@F.inv(Y[J])@Y[I]; return 100*np.linalg.norm(Q[:,:3,3],axis=1),F.rot_angle_deg(Q[:,:3,:3])
def checks(X,gp,gZ,lp,lZ):
    n=len(X); gap=[(int(i),int(j),Z) for (i,j),Z in zip(gp,gZ)]; m=BE.gap1_resid(X,gap); sc,sr=m[0]/2.175,math.radians(m[1])/2.175; r={"loops":len(lp)}
    if len(lp)>1500: q=np.random.default_rng(0).choice(len(lp),1500,replace=False); lp,lZ=lp[q],lZ[q]
    I=np.concatenate([gp[:,0],lp[:,0]]).astype(int); J=np.concatenate([gp[:,1],lp[:,1]]).astype(int); Zi=F.inv(np.concatenate([gZ,lZ])); isl=np.arange(len(I))>=len(gp); li,lj,Zl=I[isl],J[isl],Zi[isl]; blk=np.minimum((np.arange(n)*B)//n,B-1)
    def model(P0,joint):
        S=BE.path_s(P0); P=np.array([1/math.radians(10)**2]*3+([1/0.1**2]*3 if joint else [])); M=len(P); ap=lambda t: DT.apply_wv(P0,t[:3],t[3:] if joint else np.zeros(3),S); res=lambda t: (lambda Y: F.se3_log(Zi@F.inv(Y[J])@Y[I])/SIG)(ap(t))
        def gn(th,keep,its):
            for it in range(its):
                e=res(th); h=1e-5; Jc=np.stack([(res(th+h*np.eye(M)[a])-res(th-h*np.eye(M)[a]))/(2*h) for a in range(M)],2); q=np.linalg.norm(e,axis=1); w=np.where(q>1,1/np.maximum(q,1e-12),1.0)*keep
                st=-np.linalg.solve(np.einsum("e,eki,ekj->ij",w,Jc,Jc)+np.diag(P),np.einsum("e,eki,ek->i",w,Jc,e)+P*th); th=th+st
                if np.abs(st).max()<1e-6: break
            return th
        return ap,res,gn,M
    def nodrift(P0): ap,_,gn,M=model(P0,True); return ap(gn(np.zeros(M),np.ones(len(I)),5))
    # jitter: correction from neighbouring frames only, smooth drift removed from both sides, position judged with the corrected orientations
    Y=SP.lm(SP.SplitProblem(X,gap,3*sc,3*sr),X)[0]; Q=Y.copy(); Q[:,:3,3]=X[:,:3,3]; a,b,c=nodrift(X),nodrift(Y),nodrift(Q); ra,rb,rc=nm(Zl,a,li,lj),nm(Zl,b,li,lj),nm(Zl,c,li,lj)
    def noheading(P0):                                             # rotation drift fitted on the orientations alone, so that position jitter cannot disturb it
        S=BE.path_s(P0); th=np.zeros(3); R0=P0[:,:3,:3]; Zr=Zi[:,:3,:3]
        def rot(t): return np.array([F.so3_exp(v) for v in np.outer(S,t)])@R0
        def res(t): Q=rot(t); return F.so3_log(Zr@np.swapaxes(Q[J],1,2)@Q[I])/SIG[3:]
        for it in range(6):
            e=res(th); hh=1e-5; Jc=np.stack([(res(th+hh*np.eye(3)[a])-res(th-hh*np.eye(3)[a]))/(2*hh) for a in range(3)],2); q=np.linalg.norm(e,axis=1); w=np.where(q>1,1/np.maximum(q,1e-12),1.0)
            st=-np.linalg.solve(np.einsum("e,eki,ekj->ij",w,Jc,Jc)+np.eye(3)/math.radians(10)**2,np.einsum("e,eki,ek->i",w,Jc,e)+th/math.radians(10)**2); th=th+st
            if np.abs(st).max()<1e-6: break
        return np.median(np.degrees(np.linalg.norm(res(th)[isl]*SIG[3:],axis=1)))
    r["jit_rot"]=1-float(noheading(Y)/noheading(X)); r["jit_rot_raw"]=1-float(np.median(nm(Zl,Y,li,lj)[1])/np.median(nm(Zl,X,li,lj)[1])); r["jit_pos"]=1-float(np.median(rb[0])/np.median(rc[0])); r["noise"]=[float(np.median(rb[0])),float(np.median(rb[1]))]
    for tag,joint in (("rot",False),("joint",True)):
        ap,res,gn,M=model(X,joint); full=gn(np.zeros(M),np.ones(len(I)),8); x0=res(np.zeros(M)); xs,ys=[],[]
        for q in range(B):
            t=(blk[I]==q)|(blk[J]==q); h=t&isl
            if h.any(): xs.append(x0[h]); ys.append(res(gn(full,(~t).astype(float),3))[h])
        x,y=np.concatenate(xs),np.concatenate(ys); p=x-y; nx,ny,np_=np.linalg.norm(x,axis=1),np.linalg.norm(y,axis=1),np.linalg.norm(p,axis=1); top=np_>=np.median(np_); cap=np.quantile(nx,.95)
        sl=[float((u*v).sum()/max((v*v).sum(),1e-12)) for u,v in zip(xs,[a-b for a,b in zip(xs,ys)])]
        r[tag]={"fit":[float(np.degrees(np.linalg.norm(full[:3]))),float(100*np.linalg.norm(full[3:])) if joint else 0.0],"median":1-float(np.median(ny)/np.median(nx)),"rms":1-float(np.sqrt((np.minimum(ny,cap)**2).mean()/(np.minimum(nx,cap)**2).mean())),
                "top":1-float(np.median(ny[top])/np.median(nx[top])),"slope":float((x*p).sum()/max((p*p).sum(),1e-12)),"slope_blocks":[round(v,2) for v in sl],
                "rotmed":1-float(np.median(np.linalg.norm(y[:,3:],axis=1))/np.median(np.linalg.norm(x[:,3:],axis=1))),"posmed":1-float(np.median(np.linalg.norm(y[:,:3],axis=1))/np.median(np.linalg.norm(x[:,:3],axis=1)))}
    return r
part,parts,k=int(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]); T=[]
if k==4:
    for d in sorted(glob.glob(H+"outputs/fr[13]/traj/*_e1s")): T.append(("final",d,None))
ENT=20261223; KID={"pose_rot":1,"pose_trans":2,"drift_trans":3}
SIZE={"pose_rot":(0.241,1.04,4.44),"pose_trans":(0.406,1.74,7.46),"drift_yaw":(0.0237,0.0981,0.406),"drift_trans":(0.461,1.98,8.37)}
C={"rotation jitter":("pose_rot",),"position jitter":("pose_trans",),"mixed jitter":("pose_rot","pose_trans"),"heading drift":("drift_yaw",),"translation drift":("drift_trans",)}
for n,s in (("fr1_room",11),("fr1_plant",12),("fr1_teddy",13),("fr2_desk",21),("fr2_xyz",22),("fr2_dishes",23),("fr3_teddy",31),("fr3_structure_texture_near",33)):
    for c,l in [("clean",0)]+[(c,l) for c in C for l in (3,4,5)]: T.append(("new",n,(s,c,l)))
for kind,d,q in T[part::parts]:
    if kind=="final":
        n0=os.path.basename(d)[:-4]; s=n0[:3]; kk=int(n0[-1]); rec=json.load(open(d+"/solve_record.json")); z=np.load(d+"/edges_v4p.npz",allow_pickle=False); X=np.load([f for f in (H+"data/pkg/%s/%s/train/X.npz"%(s,c) for c in (n0,n0[:-3])) if os.path.exists(f)][0],allow_pickle=False)["X"].astype(float)
        gp,gZ,lp,lZ=z["gap_pairs"],z["gap_Z"],z["loop_pairs"],z["loop_Z"].reshape(-1,4,4)
        if not len(lp): b=[u for u in n0[4:-3].split("__") if u.startswith(("exposure","blur"))]; u=np.load(H+"outputs/%s/traj/%s_%s_k%d_e1s/edges_v4p.npz"%(s,s,"__".join(b) or "clean",kk),allow_pickle=False); lp,lZ=u["loop_pairs"],u["loop_Z"].reshape(-1,4,4)
        h={"kind":kind,"name":n0,"s":s,"k":kk,"old":"input" if rec["Y_equals_X"] else rec["branch"],"ratio":[rec["jitter_test"]["ratio_trans"],rec["jitter_test"]["ratio_rot"]]}
    else:
        sid,c,l=q; f="seq/%s/"%d; X=np.load(f+"pkg/X.npz")["X"].astype(float); z=np.load(f+"edges_k%d.npz"%k); gp,gZ,lp,lZ=z["gap_pairs"],z["gap_Z"],z["loop_pairs"],z["loop_Z"].reshape(-1,4,4)
        for u in (C[c] if l else ()): X,_=VP.perturb_poses(u,SIZE[u][l-3],X,np.random.default_rng(np.random.SeedSequence([ENT,sid,KID[u],k])).standard_normal((len(X),3)) if u in KID else None)
        h={"kind":kind,"name":d,"k":k,"c":c,"l":l}
    print(json.dumps(dict(h,**checks(X,gp,gZ,lp,lZ))),flush=True)
