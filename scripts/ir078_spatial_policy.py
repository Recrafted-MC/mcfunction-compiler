"""Research-only offline routing hypotheses. No mod/runtime integration."""
POLICIES=("native","indexed","cap8","cap16","cap32","extent","extent_termination")
VALIDATE=("cap8","cap16","extent_termination")
def route(policy,n,extent,early):
    """n: conservative upper bound on selected index size, None if unknown.
    extent: radius or maximum AABB half-span proxy, not a density estimate.
    early: finite arbitrary result limit can abort traversal.
    """
    if n is None or n<0 or extent is None or extent<0:return "native"
    if policy=="native":return "native"
    if policy=="indexed":return "indexed"
    if policy.startswith("cap"):cap=int(policy[3:])
    elif policy in ("extent","extent_termination"):
        cap=8 if extent<=3 else 16 if extent<=25 else 32
        if policy=="extent_termination" and early:cap=16
    else:raise ValueError(policy)
    return "indexed" if n<=cap else "native"

def evaluate(cases,policy,quality_only=True):
    """Equal query weight per cell and replicate; no overhead correction.
    Separate actual route penalty vs native from missed index opportunity.
    """
    rows=[c for c in cases if not quality_only or all(t["quality"] for t in c["timing"])]
    total_native=total_index=total_policy=total_oracle=0.0
    regrets=[];penalties=[];wrong=qualified=selected=0
    for c in rows:
        chosen=route(policy,c["n"],c["extent"],c["early"])
        selected+=chosen=="indexed"
        if c["replicated_winner"]!="inconclusive":
            qualified+=1;wrong+=chosen!=c["replicated_winner"]
        for t in c["timing"]:
            n,i=t["means"]["native"],t["means"]["indexed"]
            assert n>0 and i>0
            actual=t["means"][chosen]
            total_native+=n;total_index+=i;total_policy+=actual;total_oracle+=min(n,i)
            regrets.append(actual/min(n,i)-1)
            if chosen=="indexed":penalties.append(i/n-1)
    return {"cells":len(rows),"indexed_cells":selected,"qualified":qualified,"wrong":wrong,
            "reduction_vs_native":1-total_policy/total_native if rows else None,
            "reduction_vs_indexed":1-total_policy/total_index if rows else None,
            "aggregate_oracle_regret":total_policy/total_oracle-1 if rows else None,
            "max_oracle_regret":max(regrets,default=0),
            "mean_relative_oracle_regret":sum(regrets)/len(regrets) if regrets else None,
            "max_index_penalty_vs_native":max([0]+penalties)}
