"""Level construction with workforce reservations; preserves paid daily projects."""
from core.construction import Construction as OriginalConstruction, duration
from .runtime import CONFIG


def bound_construction(runtime):
    class Construction(OriginalConstruction):
        def start(self,p,b,owner,day,owners,controllers,economy,treasury,costs):
            if p not in economy or owners.get(p)!=owner or controllers.get(p)!=owner:return False,'Construction requires owned and controlled land.'
            if b not in CONFIG['buildings'] or b not in costs:return False,'Unknown building.'
            if self.pending(p,b):return False,'This building is already under construction.'
            if b=='Fort' and economy[p]['trade_type_1']['levels'].get(b,0):return False,'Fort already exists.'
            error=runtime.workforce_message(p,b)
            if error:return False,error
            if treasury.get(str(owner),0)<costs[b]:return False,'Insufficient treasury.'
            days=duration(b);treasury[str(owner)]=round(treasury[str(owner)]-costs[b],2)
            self.jobs.setdefault(p,{})[b]=dict(owner=owner,start_day=day,last_day=day,progress=0,days=days)
            return True,f'{b} level construction started ({days} days; {costs[b]} ducats paid).'

        def advance(self,day,owners,controllers,economy):
            events=[]
            for p,jobs in list(self.jobs.items()):
                for b,j in list(jobs.items()):
                    if p not in economy or owners.get(p)!=j['owner']:
                        del jobs[b];events.append(('cancelled',p,b));continue
                    if day<=j['last_day']:continue
                    j['last_day']=day
                    if controllers.get(p)!=j['owner']:continue
                    j['progress']+=1
                    if j['progress']>=j['days']:
                        levels=economy[p]['trade_type_1']['levels'];levels[b]=levels.get(b,0)+1
                        if b not in economy[p]['buildings']:economy[p]['buildings'].append(b)
                        del jobs[b];events.append(('completed',p,b));runtime.invalidate()
                if not jobs:self.jobs.pop(p,None)
            return events
    return Construction
