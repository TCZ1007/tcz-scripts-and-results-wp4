#!/usr/bin/env python3
"""Diagnosis only (after the result of rule 23.24 was read): which inputs were made worse, which heading drifts were missed, how far exact poses stay from the limits.
    python diag_heldout_details.py outputs/diagnostics/heldout_test.jsonl"""
import sys
import json,glob,collections,statistics
R=[json.loads(l) for l in open(sys.argv[1])]
print("made worse by more than 0.5 cm or 0.5 deg:")
for m in ("heldout","fixed"):
    c=collections.Counter()
    for r in R:
        b,a=r["before"],r[m]["after"]
        if a["pos"]>b["pos"]+0.5 or a["rot"]>b["rot"]+0.5:
            c[(r["name"],r["cond"],r["level"])]+=1
            if m=="heldout": print("  new",r["name"],r["cond"],"L%d k%d %s: %.2f cm %.2f deg -> %.2f cm %.2f deg | gains rot %.0f joint %.0f %%"%(r["level"],r["k"],r[m]["decision"],b["pos"],b["rot"],a["pos"],a["rot"],100*r[m]["drift_rot"],100*r[m]["drift_joint"]))
    if m=="fixed": print("  fixed",{"%s %s L%d"%k:v for k,v in c.items()})
print("\nheading drift: before -> fixed | new, gains")
for r in R:
    if r["cond"]=="heading drift" and r["level"]>3 and r["loops"]>=10: print("  %-38s L%d k%d  %.2f cm %.2f deg -> fixed %-17s %.2f %.2f | new %-17s %.2f %.2f | drift gain rot %4.0f joint %4.0f, jitter %3.0f %3.0f"%(r["name"],r["level"],r["k"],r["before"]["pos"],r["before"]["rot"],r["fixed"]["decision"],*r["fixed"]["after"].values(),r["heldout"]["decision"],*r["heldout"]["after"].values(),*[100*r["heldout"][g] for g in ("drift_rot","drift_joint","jitter_rot","jitter_pos")]))
P=[r for r in R if r["loops"]>=10]; hi=lambda f,S:max(((100*f(r),r["name"],r["cond"],r["level"],r["k"]) for r in S))
E=[r for r in P if r["cond"]=="clean"]; print("\nexact poses, largest gain: jitter",hi(lambda r:max(r["heldout"]["jitter_rot"],r["heldout"]["jitter_pos"]),E),"drift",hi(lambda r:max(r["heldout"]["drift_rot"],r["heldout"]["drift_joint"]),E))
lo=lambda f,S:min(((100*f(r),r["name"],r["cond"],r["level"],r["k"]) for r in S))
print("jitter L5, smallest gain of the disturbed part: rot",lo(lambda r:r["heldout"]["jitter_rot"],[r for r in P if r["level"]==5 and r["cond"] in("rotation jitter","mixed jitter")]),"pos",lo(lambda r:r["heldout"]["jitter_pos"],[r for r in P if r["level"]==5 and r["cond"] in("position jitter","mixed jitter")]))
print("jitter L4, smallest gain: rot",lo(lambda r:r["heldout"]["jitter_rot"],[r for r in P if r["level"]==4 and r["cond"] in("rotation jitter","mixed jitter")]),"pos",lo(lambda r:r["heldout"]["jitter_pos"],[r for r in P if r["level"]==4 and r["cond"] in("position jitter","mixed jitter")]))
print("same outcome for exact poses if the limits had been: ",[(tj,td,sum(all(max(r["heldout"]["jitter_rot"],r["heldout"]["jitter_pos"])<tj and max(r["heldout"]["drift_rot"],r["heldout"]["drift_joint"])<td for r in E if r["name"]==n) for n in {r["name"] for r in E})) for tj,td in ((.15,.10),(.12,.08),(.20,.12),(.30,.2))])
for m in ("fixed","heldout"):
    print(m,"L5 jitter all nine:",sum(r["level"]==5 and "jitter" in r["cond"] and r[m]["decision"]=="corrects jitter" for r in R),"of 81; heading L5 with loops better",sum(r["cond"]=="heading drift" and r["level"]==5 and all(r[m]["after"][u]<r["before"][u] for u in("pos","rot")) for r in P),"of 21, L4",sum(r["cond"]=="heading drift" and r["level"]==4 and all(r[m]["after"][u]<r["before"][u] for u in("pos","rot")) for r in P))

# is jitter recognised where it exists, and not reported where it does not?  (same stored decisions, tabulated after the result was read)
J=("rotation jitter","position jitter","mixed jitter"); med=statistics.median
print("\nreported as jitter, recordings with at least ten loops")
for m in ("heldout","fixed"):
    f=lambda S:"%d/%d"%(sum(r[m]["decision"]=="corrects jitter" for r in S),len(S))
    print("  %-8s input without jitter %s (exact %s, heading drift %s, translation drift %s) | jitter L3 %s, L4 %s, L5 %s"%(m,f([r for r in P if r["cond"] not in J]),*[f([r for r in P if r["cond"]==c]) for c in ("clean","heading drift","translation drift")],*[f([r for r in P if r["cond"] in J and r["level"]==l]) for l in (3,4,5)]))
D=[r for r in P if r["heldout"]["decision"]=="corrects jitter"]
print("  new decision names the disturbed part (rotation, position, both) correctly in %d of %d"%(sum(r["heldout"]["part"]=={J[0]:"r",J[1]:"p",J[2]:"rp"}[r["cond"]] for r in D),len(D)))
for g,own in (("jitter_rot",(J[0],J[2])),("jitter_pos",(J[1],J[2]))):
    print("  %s, gain in percent (min, median, max): no jitter"%g,*["%.1f"%(100*h([r["heldout"][g] for r in P if r["cond"] not in J])) for h in (min,med,max)],*["| L%d %.1f %.1f %.1f"%(l,*[100*h([r["heldout"][g] for r in P if r["cond"] in own and r["level"]==l]) for h in (min,med,max)]) for l in (3,4,5)])
print("error of the disturbed part where jitter was corrected, median before -> after (better/worse), all nine")
for m in ("heldout","fixed"):
    for l in (3,4,5):
        for u,own in (("rot",(J[0],J[2])),("pos",(J[1],J[2]))):
            S=[(r["before"][u],r[m]["after"][u]) for r in R if r["cond"] in own and r["level"]==l and r[m]["decision"]=="corrects jitter" and (m=="fixed" or u[0] in r[m]["part"])]
            if S: print("  %-8s L%d %s n=%d %.2f -> %.2f (%d/%d)"%(m,l,u,len(S),med([a for a,_ in S]),med([b for _,b in S]),sum(b<a for a,b in S),sum(b>a for a,b in S)))
