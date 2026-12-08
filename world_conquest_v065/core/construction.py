"""Paid, daily construction shared by player and AI; effects start at completion."""
import copy,json
from pathlib import Path
RULES=json.loads((Path(__file__).resolve().parents[1]/'data/content/construction.json').read_text())
def duration(building):
    value=RULES['buildings'].get(building,RULES['default_days'])
    if type(value) is not int or value<1:raise ValueError('Invalid construction duration')
    return value
class Construction:
    def __init__(self):self.jobs={}
    def pending(self,province,building):return self.jobs.get(province,{}).get(building)
    def start(self,p,b,owner,day,owners,controllers,economy,treasury,costs):
        if p not in economy or owners.get(p)!=owner or controllers.get(p)!=owner:return False,'Construction requires owned and controlled land.'
        if b not in costs:return False,'Unknown building.'
        if b in economy[p].get('buildings',()) or self.pending(p,b):return False,'Building already exists or is under construction.'
        cost=costs[b]
        if treasury.get(str(owner),0)<cost:return False,'Insufficient treasury.'
        days=duration(b)
        treasury[str(owner)]-=cost
        self.jobs.setdefault(p,{})[b]=dict(owner=owner,start_day=day,last_day=day,progress=0,days=days)
        return True,f'{b} construction started ({days} days; {cost} gold paid).'
    def advance(self,day,owners,controllers,economy):
        events=[]
        for p,jobs in list(self.jobs.items()):
            for b,job in list(jobs.items()):
                if owners.get(p)!=job['owner'] or p not in economy:
                    del jobs[b];events.append(('cancelled',p,b));continue
                if day<=job['last_day']:continue
                job['last_day']=day
                if controllers.get(p)!=job['owner']:continue
                job['progress']+=1
                if job['progress']>=job['days']:
                    if b not in economy[p]['buildings']:economy[p]['buildings'].append(b)
                    del jobs[b];events.append(('completed',p,b))
            if not jobs:self.jobs.pop(p,None)
        return events
    def to_payload(self):return copy.deepcopy(self.jobs)
    @classmethod
    def from_payload(cls,payload,territories,costs,players):
        result=cls()
        if not isinstance(payload,dict):raise ValueError('Invalid construction projects')
        for p,jobs in payload.items():
            if p not in territories or not isinstance(jobs,dict):raise ValueError('Invalid construction province')
            for b,j in jobs.items():
                if b not in costs or not isinstance(j,dict) or set(j)!=set(('owner','start_day','last_day','progress','days')):raise ValueError('Invalid construction building')
                if any(type(v) is not int for v in j.values()) or not 0<=j['owner']<players or not 1<=j['start_day']<=j['last_day'] or not 0<=j['progress']<j['days']:raise ValueError('Invalid construction clock')
        result.jobs=copy.deepcopy(payload);return result
