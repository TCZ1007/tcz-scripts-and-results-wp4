#!/usr/bin/env python3
"""Summary of diag_adaptive_checks.py (post hoc exploration): how far apart are the inputs that must be corrected and those that must be left alone, does
the decision stay the same as in the final experiment, and how much depends on the two limits?
    python diag_adaptive_checks_summary.py outputs/diagnostics/adaptive_checks.jsonl"""
import json, sys, collections
R=[json.loads(l) for l in open(sys.argv[1])]; pc=lambda x:"%3.0f"%(100*x)
A=[r for r in R if r["kind"]=="final"]; N=[r for r in R if r["kind"]=="new"]; print(len(A),"solved inputs of desk and office,",len(N),"inputs of the new recordings with loops")
dr=lambda r: max(r["rot"]["top"],r["joint"]["top"])
short=lambda r: r["name"] if r["kind"]=="final" else "%s %s L%d k%d"%(r["name"],r["c"],r["l"],r["k"])
def sep(title,yes,no,f,m=5):
    y=sorted((f(r),short(r)) for r in yes); n=sorted(((f(r),short(r)) for r in no),reverse=True)
    print("%-34s act (%3d) lowest:  %s"%(title,len(y),", ".join("%s %s"%(pc(a),b) for a,b in y[:m]))); print("%-34s leave (%3d) highest: %s"%("",len(n),", ".join("%s %s"%(pc(a),b) for a,b in n[:m])))
print("\nDESK, OFFICE against the old flags"); sep("rotation jitter",[r for r in A if r["ratio"][1]>4],[r for r in A if r["ratio"][1]<=4],lambda r:r["jit_rot"],8); sep("position jitter",[r for r in A if r["ratio"][0]>4],[r for r in A if r["ratio"][0]<=4],lambda r:r["jit_pos"])
nj=[r for r in A if max(r["ratio"])<=4]; sep("drift",[r for r in nj if r["old"]!="input"],[r for r in nj if r["old"]=="input"],dr,8)
print("\nNEW recordings"); H={"jit_rot":("rotation jitter","mixed jitter"),"jit_pos":("position jitter","mixed jitter")}
for q in H: sep(q+" (L4, L5 against none)",[r for r in N if r["c"] in H[q] and r["l"]>3],[r for r in N if r["c"] not in H[q]],lambda r:r[q])
sep("drift (L5 against exact)",[r for r in N if "drift" in r["c"] and r["l"]==5],[r for r in N if r["c"]=="clean"],dr,8)
TJ,TD=0.25,0.10
def new(r):
    if r["loops"]<10: return "input"
    a,b=r["jit_rot"]>=TJ,r["jit_pos"]>=TJ
    return "jitter "+"rp"[0]*a+"p"*b if a or b else ("drift" if dr(r)>=TD else "input")
def old(r): a,b=r["ratio"][1]>4,r["ratio"][0]>4; return "jitter "+"r"*a+"p"*b if a or b else ("input" if r["old"]=="input" else "drift")
d=[(short(r),old(r),new(r),pc(r["jit_rot"]),pc(r["jit_pos"]),pc(dr(r))) for r in A if old(r)!=new(r)]; print("\nlimits: jitter %.0f %%, drift %.0f %%: same decision on desk and office in %d of %d; different:"%(100*TJ,100*TD,len(A)-len(d),len(A)))
for x in d: print("   ",x)
G=collections.defaultdict(lambda: collections.defaultdict(list))
for r in N: G[r["name"]][(r["c"],r["l"])].append(r)
print("\nrecording                    exact poses: decision, drift check, jitter checks | jitter L4 L5 found | heading L4 L5 found | shift L4 L5 found   (of 9, 9, 3, 3, 3, 3)")
for n in G:
    g=G[n]; c=sorted(g[("clean",0)],key=lambda r:r["k"]); cnt=lambda C,l,w: sum(new(r).startswith(w) for q in C for r in g[(q,l)])
    print("%-28s %-22s drift %s  rot %s  pos %s | %d %d | %d %d | %d %d"%(n,",".join(new(r) for r in c)," ".join(pc(dr(r)) for r in c)," ".join(pc(r["jit_rot"]) for r in c)," ".join(pc(r["jit_pos"]) for r in c),cnt(H["jit_rot"]+("position jitter",),4,"jitter"),cnt(H["jit_rot"]+("position jitter",),5,"jitter"),cnt(("heading drift",),4,"drift"),cnt(("heading drift",),5,"drift"),cnt(("translation drift",),4,"drift"),cnt(("translation drift",),5,"drift")))
print()
def new2(r,TJ,TD):
    if r["loops"]<10: return "input"
    a,b=r["jit_rot"]>=TJ,r["jit_pos"]>=TJ; return "jitter "+"r"*a+"p"*b if a or b else ("drift" if dr(r)>=TD else "input")
print("jitter limit, drift limit | same decision as the final experiment (of %d) | exact poses unchanged (of 8 recordings with loops) | L5 jitter found (of 72) | L5 heading drift found (of 24)"%len(A))
for TJ in (0.15,0.20,0.25,0.30):
    for TD in (0.05,0.08,0.10,0.15,0.20,0.25):
        c={n:all(new2(r,TJ,TD)=="input" for r in N if r["name"]==n and r["c"]=="clean") for n in {r["name"] for r in N}}
        print("%.2f %.2f | %3d | %d | %2d | %2d"%(TJ,TD,sum(old(r)==new2(r,TJ,TD) for r in A),sum(c.values()),sum(new2(r,TJ,TD).startswith("jitter") for r in N if "jitter" in r["c"] and r["l"]==5),sum(new2(r,TJ,TD)=="drift" for r in N if r["c"]=="heading drift" and r["l"]==5)))
