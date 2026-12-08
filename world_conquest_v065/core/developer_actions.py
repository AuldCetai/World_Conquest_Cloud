"""Explicit developer actions; no automatic per-turn work."""

def neighbouring_nations(territories,owners,neighbours,active):
    """Unique owned land-border pairs; exclude water, neutral and barriers."""
    active=set(active)
    pairs=set()
    for province,record in territories.items():
        a=owners.get(province)
        if record[2] in ('Sea Zone','Ocean') or a not in active:continue
        for other in neighbours.get(province,()):
            b=owners.get(other)
            if other not in territories or territories[other][2] in ('Sea Zone','Ocean'):continue
            if b in active and a!=b:pairs.add(tuple(sorted((a,b))))
    return sorted(pairs)

def declare_neighbour_wars(pairs,relation,declare):
    """Use ordinary war rules, trying the reverse if a subject cannot initiate."""
    started=blocked=0
    for a,b in pairs:
        if relation(a,b)=='war':continue
        accepted=declare(a,b)
        if accepted is False:accepted=declare(b,a)
        if accepted is False:blocked+=1
        else:started+=1
    return started,blocked
