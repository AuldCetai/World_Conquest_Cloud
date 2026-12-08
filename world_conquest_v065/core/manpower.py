"""National reserves measured in people, supplied by controlled infrastructure."""
def manpower_limits(owner,owners,controllers,economy,provinces=None):
    capacity=regeneration=0
    for province in owners if provinces is None else provinces:
        ruler=owners.get(province)
        if ruler!=owner or controllers.get(province)!=owner or economy.get(province,{}).get('resource')=='none':continue
        infrastructure=max(0,int(economy.get(province,{}).get('development',{}).get('Infrastructure',0)))
        capacity+=600+200*infrastructure
        regeneration+=5+5*infrastructure
    return capacity,regeneration
