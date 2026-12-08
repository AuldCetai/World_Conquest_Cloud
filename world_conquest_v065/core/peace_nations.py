"""Read-only core-based peace eligibility and deterministic land assignments."""
from collections import Counter

def candidates(payer,owners,cores):
    alive=set(owners.values());dormant={};returns={}
    for p,owner in owners.items():
        if owner!=payer:continue
        for target in cores.get(p,()):
            if target==payer:continue
            (returns if target in alive else dormant).setdefault(target,[]).append(p)
    return {k:sorted(v) for k,v in sorted(dormant.items())},{k:sorted(v) for k,v in sorted(returns.items())}

def liberate_assignments(targets,available):
    # Maximum matching gives each releasable tag a distinct seed province.
    # Extra/shared land then goes to the least supplied tag, stable ID ties.
    seeds={}
    def match(tag,seen):
        for p in available[tag]:
            if p in seen:continue
            seen.add(p)
            if p not in seeds or match(seeds[p],seen):seeds[p]=tag;return True
        return False
    blocked=[]
    for tag in sorted(targets):
        if not match(tag,set()):blocked.append(tag)
    released=set(seeds.values());assignment=dict(seeds);counts=Counter(assignment.values())
    for p in sorted({p for tag in released for p in available[tag]}-assignment.keys()):
        tag=min((t for t in released if p in available[t]),key=lambda t:(counts[t],t));assignment[p]=tag;counts[tag]+=1
    return assignment,blocked

def resolve(terms,payer,owners,cores,selected,liberation_cost=80,return_cost=50,all_bundle=False,conflicts='skip'):
    liberate=terms.get('liberate',[]);targets=terms.get('return_cores',[])
    if not isinstance(liberate,list) or not isinstance(targets,list):raise ValueError('Core-peace nations must be lists.')
    if not liberate and not targets:return dict(assignments={},liberated=[],returned=[],blocked=[],cost=0)
    dormant,returns=candidates(payer,owners,cores)
    for values,options in ((liberate,dormant),(targets,returns)):
        if not isinstance(values,list) or any(type(t) is not int or t not in options for t in values) or len(values)!=len(set(values)):raise ValueError('Invalid or duplicate core-peace nation.')
    if all_bundle and liberate and set(liberate)!=set(dormant):raise ValueError('Liberation requires all eligible dormant nations.')
    assignments,blocked=liberate_assignments(liberate,dormant)
    if blocked and conflicts=='reject':raise ValueError('Selected dormant nations have conflicting core provinces; choose between them.')
    for target in targets:
        for p in returns[target]:
            if p in assignments:raise ValueError('Liberation and core return overlap on '+p)
            assignments[p]=target
    if set(assignments)&selected:raise ValueError('A province cannot be ceded and liberated/returned twice.')
    selected.update(assignments)
    price=(liberation_cost*(1 if all_bundle else len(set(assignments.values())&set(liberate))) if liberate else 0)+return_cost*len(targets)
    return dict(assignments=assignments,liberated=sorted(set(assignments.values())&set(liberate)),returned=targets,blocked=blocked,cost=price)
