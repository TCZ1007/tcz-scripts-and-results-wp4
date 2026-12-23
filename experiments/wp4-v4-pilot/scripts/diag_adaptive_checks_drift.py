#!/usr/bin/env python3
"""Exploration only (post hoc, see diag_adaptive_checks.py): pose error of every possible drift correction for the inputs in which the check finds no jitter, and what
three ways of accepting a correction would do with them: V1 either drift model helps on the left-out loops -> correction of Method B; V2 the model that Method B would
apply must itself help; V3 the model that helps more is applied.  The reference poses are used only to measure the error.
    python -I diag_adaptive_checks_drift.py <bundle> <part> <parts>   > part.jsonl     (run in ~/wp4v4p/thr_new; adapt/checks.jsonl = outputs/diagnostics/adaptive_checks.jsonl)
    python -I diag_adaptive_checks_drift.py table <file with the lines of all parts>"""
import json,sys
if sys.argv[1]=="table":
    R=[json.loads(l) for l in open(sys.argv[2])]; A=[r for r in R if r["kind"]=="final"]; N=[r for r in R if r["kind"]=="new"]; print(len(A),"desk/office,",len(N),"new")
    def V1(r,t): return r["branch"] if max(r["top"])>=t else "input"                       # current: either model helps -> correction of Method B
    def V2(r,t): b=r["branch"]; return b if b!="input" and r["top"][b=="joint"]>=t else "input"   # the correction that Method B would apply must itself help
    def V3(r,t): b="joint" if r["top"][1]>r["top"][0] else "rot"; return b if max(r["top"])>=t else "input"  # the better model on the left-out loops
    H={"heading drift":(0,1),"translation drift":(0,),"clean":(0,1)}
    print("variant limit | desk/office: same as final, became input (baseline run exists), other correction (new training) | exact poses of new recordings unchanged of 8 | new recordings, inputs: heading L4, L5, shift L4, L5, better/worse (of those without jitter finding) | small or no drift made worse: heading L3, shift L3, small jitter")
    for nm,V in (("V1",V1),("V2",V2),("V3",V3)):
        for t in (0.05,0.10,0.12,0.15,0.20,0.25):
            o=lambda r:"input" if r["old"]=="input" else ("joint" if "joint" in r["old"] else "rot")
            same=sum(V(r,t)==o(r) for r in A); inp=sum(V(r,t)!=o(r) and V(r,t)=="input" for r in A); ot=len(A)-same-inp
            cl={n:all(V(r,t)=="input" for r in N if r["name"]==n and r["c"]=="clean") for n in {r["name"] for r in N}}
            def bw(c,l):
                q=[r for r in N if r["c"]==c and r["l"]==l]; h=H.get(c,(0,1)); e=[(r["input"],r[V(r,t)]) for r in q]
                return "%d/%d of %d"%(sum(all(y[i]<x[i]-1e-9 for i in h) for x,y in e),sum(any(y[i]>x[i]+1e-9 for i in h) for x,y in e),len(q))
            sm=sum(V(r,t)!="input" and any(r[V(r,t)][i]>r["input"][i]+0.05 for i in (0,1)) for r in N if r["l"]==3 and "jitter" in r["c"]); bad=[(r["name"],r["c"],r["l"],r["k"]) for r in N if V(r,t)!="input" and r[V(r,t)][0]>r["input"][0]+0.5]
            print("%s %.2f | %2d, %d, %d | %d | %s, %s, %s, %s | %s, %s, %d | position worse by > 0.5 cm: %d"%(nm,t,same,inp,ot,sum(cl.values()),bw("heading drift",4),bw("heading drift",5),bw("translation drift",4),bw("translation drift",5),bw("heading drift",3),bw("translation drift",3),sm,len(bad)))
    print("\nposition worse by more than 0.5 cm at 10 %:")
    for nm,V in (("V1",V1),("V2",V2),("V3",V3)):
        for r in N+A:
            b=V(r,.10)
            if b!="input" and r[b][0]>r["input"][0]+0.5: print("  ",nm,r["name"],r.get("c",""),"L%s k%d %s: %.2f cm %.2f deg -> %.2f cm %.2f deg  held-out rot %.0f joint %.0f %%"%(r.get("l",""),r["k"],b,*r["input"],*r[b],100*r["top"][0],100*r["top"][1]))
    print("\ndesk/office translation drift: error of each choice")
    for r in sorted(A,key=lambda r:r["name"]):
        if "drift_trans" in r["name"]: print("   %-32s before %.2f %.2f | rot %.2f %.2f | joint %.2f %.2f | held-out rot %.0f joint %.0f | old %s"%(r["name"],*r["input"],*r["rot"],*r["joint"],100*r["top"][0],100*r["top"][1],r["branch"]))
    sys.exit()
import glob,os
sys.path[:0]=[sys.argv[1]+"/Towards_Robuster_3DGS",sys.argv[1]+"/wp2gen",sys.argv[1]]; sys.dont_write_bytecode=True
import numpy as np
from robust3dgs.v4p import backend as BE, drift_t as DT, fastpg as F
import v2_pert as VP
H=os.path.expanduser("~/wp4v4p/"); ENT,KID=20261223,{"pose_rot":1,"pose_trans":2,"drift_trans":3}
SIZE={"pose_rot":(0.241,1.04,4.44),"pose_trans":(0.406,1.74,7.46),"drift_yaw":(0.0237,0.0981,0.406),"drift_trans":(0.461,1.98,8.37)}
C={"rotation jitter":("pose_rot",),"position jitter":("pose_trans",),"mixed jitter":("pose_rot","pose_trans"),"heading drift":("drift_yaw",),"translation drift":("drift_trans",)}
SID={"fr1_room":11,"fr1_plant":12,"fr1_teddy":13,"fr2_desk":21,"fr2_xyz":22,"fr2_dishes":23,"fr3_teddy":31,"fr3_structure_texture_near":33}
R=[r for r in map(json.loads,open("adapt/checks.jsonl")) if max(r["jit_rot"],r["jit_pos"])<0.25]
T=lambda p,Z:[(int(i),int(j),z) for (i,j),z in zip(p,Z)]
pk=lambda s,n:np.load([f for c in (n,n[:-3]) for f in [H+"data/pkg/%s/%s/train/X.npz"%(s,c)] if os.path.exists(f)][0],allow_pickle=False)["X"].astype(float)
for r in R[int(sys.argv[2])::int(sys.argv[3])]:
    k=r["k"]
    if r["kind"]=="final":
        s=r["s"]; X=pk(s,r["name"]); X0=pk(s,"%s_clean_k%d"%(s,k)); z=np.load(H+"outputs/%s/traj/%s_e1s/edges_v4p.npz"%(s,r["name"]),allow_pickle=False)
        if not len(z["loop_pairs"]): continue                        # the fixed limits found jitter here
    else:
        n=r["name"]; X0=np.load("seq/%s/pkg/X.npz"%n)["X"].astype(float); X=X0.copy(); z=np.load("seq/%s/edges_k%d.npz"%(n,k))
        for u in (C[r["c"]] if r["l"] else ()): X,_=VP.perturb_poses(u,SIZE[u][r["l"]-3],X,np.random.default_rng(np.random.SeedSequence([ENT,SID[n],KID[u],k])).standard_normal((len(X),3)) if u in KID else None)
    err=lambda Y:[float(100*np.sqrt(((Y[:,:3,3]-X0[:,:3,3])**2).sum(1).mean())),float(np.sqrt((F.rot_angle_deg(np.swapaxes(X0[:,:3,:3],1,2)@Y[:,:3,:3])**2).mean()))]
    L=T(z["loop_pairs"],z["loop_Z"].reshape(-1,4,4))
    if len(L)>3000: L=[L[q] for q in sorted(np.random.default_rng(0).choice(len(L),3000,replace=False))]
    E=T(z["gap_pairs"],z["gap_Z"])+L; S=BE.path_s(X); w0,Y0=BE.fit_rot_drift(X,E); w1,v1=DT.fit_wv(X,E,S); v=100*np.linalg.norm(v1); w=np.degrees(np.linalg.norm(w0))
    print(json.dumps(dict({q:r[q] for q in ("kind","name","s","k","c","l","old","loops") if q in r},top=[r["rot"]["top"],r["joint"]["top"]],branch="joint" if v>=1.40 else ("rot" if w>=0.5 else "input"),v=float(v),w=float(w),input=err(X),rot=err(Y0),joint=err(DT.apply_wv(X,w1,v1,S)))),flush=True)
