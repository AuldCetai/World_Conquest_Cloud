"""Persistent subject contracts, province projects, estates and military leaders."""
import copy
import json
import math
from pathlib import Path
from core import culture_policy

RULES=json.loads((Path(__file__).resolve().parents[1]/'data/content/nation_systems.json').read_text())


class NationSystems:
    def __init__(self, players=0):
        self.subjects={}
        self.projects={}
        self.estates={str(i):copy.deepcopy(RULES['estates']) for i in range(players)}
        self.tradition={str(i):0. for i in range(players)}
        self.leaders={}
        self.assignments={}
        self.rebellions={}
        self.rebel_progress={}
        self.receipts={}
        self.last_day=0
        self.next_leader=1
        self.culture_primary={}
        self.culture_acceptance={}
        self.culture_changes={}
        self.foreign_estates={}
        self.nomadic=[]  # Nation indexes opting into Clansmen; historical assignments TODO.

    def culture_status(self,owner,culture):return culture_policy.status(self,owner,culture)

    def change_acceptance(self,owner,culture,direction,day,present):
        return culture_policy.change(self,owner,culture,direction,day,present,RULES['culture_status_cooldown_days'])

    def accept_foreign_estate(self,owner,culture,kind,shares):
        return culture_policy.accept_estate(self,owner,culture,kind,shares,RULES)

    def toggle_privilege(self,owner,estate,privilege):return culture_policy.toggle_privilege(self,owner,estate,privilege,RULES)

    def root(self, owner):
        seen=set()
        while str(owner) in self.subjects:
            if owner in seen:raise ValueError('Cyclic subject contract')
            seen.add(owner);owner=self.subjects[str(owner)]['overlord']
        return owner

    def subject_of(self, owner, overlord):
        return owner!=overlord and self.root(owner)==overlord

    def militarily_related(self,a,b):
        def root(owner):
            seen=set()
            while str(owner) in self.subjects and self.subjects[str(owner)]['kind']=='vassal':
                if owner in seen:break
                seen.add(owner);owner=self.subjects[str(owner)]['overlord']
            return owner
        return a!=b and root(a)==root(b)

    def establish(self,overlord,subject,kind,day,at_war=lambda a,b:False):
        if (kind not in ('vassal','tributary') or overlord==subject or str(subject) in self.subjects
                or self.subject_of(overlord,subject) or str(overlord) in self.subjects
                or at_war(overlord,subject)):
            return False,'Invalid subject agreement; peace and independent parties are required.'
        self.subjects[str(subject)]=dict(overlord=overlord,kind=kind,since_day=day)
        return True,f'{kind.title()} agreement established.'

    def war_participants(self,owner):
        result={owner}
        changed=True
        while changed:
            changed=False
            for subject,contract in self.subjects.items():
                if contract['kind']=='vassal' and contract['overlord'] in result and int(subject) not in result:
                    result.add(int(subject));changed=True
        return result

    def tribute(self,owner,income,treasury,month):
        key=f'tribute:{month}:{owner}'
        if key in self.receipts:return 0
        self.receipts[key]=True
        contract=self.subjects.get(str(owner))
        if not contract:return 0
        share=RULES['vassal_income_share' if contract['kind']=='vassal' else 'tributary_income_share']
        amount=min(max(0,treasury.get(str(owner),0)),max(0,int(income*share)))
        treasury[str(owner)]-=amount
        target=str(contract['overlord']);treasury[target]=treasury.get(target,0)+amount
        return amount

    def project(self,kind,owner,province,day,owners,controllers,titles,tag,treasury,water=False):
        if kind not in ('claim','core') or province not in owners or water:
            return False,'Choose a land location.'
        holder=owners[province]
        if kind=='claim':
            if holder==owner or self.subject_of(holder,owner) or self.subject_of(owner,holder):
                return False,'Cannot fabricate on own, subject or overlord land.'
            if tag in titles.active(province,'claims',day) or tag in titles.active(province,'cores',day):
                return False,'A core or claim already exists.'
        elif holder!=owner or controllers.get(province)!=owner:
            return False,'Coring requires owned and controlled land.'
        elif tag in titles.active(province,'cores',day):
            return False,'This location is already a core.'
        key=f'{kind}:{owner}:{province}'
        if key in self.projects:return False,'This project is already in progress.'
        cost=RULES['claim_cost' if kind=='claim' else 'coring_cost']
        if treasury.get(str(owner),0)<cost:return False,'Insufficient treasury.'
        treasury[str(owner)]-=cost
        self.projects[key]=dict(kind=kind,owner=owner,province=province,tag=tag,
            start_day=day,progress=0,required_days=RULES['claim_days' if kind=='claim' else 'coring_days'])
        return True,f'{kind.title()} project started ({self.projects[key]["required_days"]} active days).'

    def justified(self,owner,target,owners,titles,tag,day):
        return any(holder==target and (tag in titles.active(p,'claims',day) or
                                      tag in titles.active(p,'cores',day)) for p,holder in owners.items())

    def cancel_invalid_projects(self,owners,province=None):
        """Reconcile ownership without advancing clocks or changing paused cores."""
        events=[]
        for key,job in list(self.projects.items()):
            p=job['province'];owner=job['owner']
            if province is not None and p!=province:continue
            invalid=(p not in owners or (job['kind']=='core' and owners.get(p)!=owner) or
                     (job['kind']=='claim' and (owners.get(p)==owner or self.subject_of(owners[p],owner))))
            if invalid:
                del self.projects[key];events.append(('cancelled',p,owner));continue
        return events

    def advance(self,*args):
        steps=self.advance_steps(*args)
        while True:
            try:next(steps)
            except StopIteration as done:return done.value
    def advance_steps(self,day,owners,controllers,economy,titles,tag_for,exhaustion,stability,budgets,garrisons):
        events=self.cancel_invalid_projects(owners)
        if day<=self.last_day:return events
        self.last_day=day
        for key,job in list(self.projects.items()):
            p=job['province'];owner=job['owner']
            if job['kind']=='core' and controllers.get(p)!=owner:continue
            job['progress']+=1
            if job['progress']>=job['required_days']:
                role='cores' if job['kind']=='core' else 'claims'
                titles.add(p,role,job['tag'],day,
                    None if role=='cores' else day+RULES['claim_lifetime_days'])
                if role=='cores':economy[p]['unrest']=max(0,float(economy[p].get('unrest',0))-20)
                events.append((job['kind'],p,owner));del self.projects[key]
        # Estate loyalty is national and cannot change inside this province pass.
        # Invocation-local only: the next day observes new privileges/loyalties.
        disloyal_by_owner={}
        for index,(p,holder) in enumerate(owners.items()):
            if index%64==0:yield ("unrest",index)
            rec=economy.get(p,{})
            if rec.get('resource')=='none':continue
            core=tag_for(holder) in titles.active(p,'cores',day)
            if holder not in disloyal_by_owner:disloyal_by_owner[holder]=culture_policy.disloyalty(self,holder,RULES)
            disloyal=disloyal_by_owner[holder]
            acceptance=culture_policy.cultural_unrest(self,holder,rec.get('demographics',{}).get('cultures',{}))
            tax=budgets.get(str(holder),{}).get('taxation',50)
            target=max(0,min(100,(0 if core else 35)+float(exhaustion.get(str(holder),0))*.45+
                max(0,60-stability.get(str(holder),75))*.5+max(0,tax-50)*.25+
                disloyal+acceptance+(15 if controllers.get(p)!=holder else 0)-min(15,garrisons.get(p,0)*3)))
            current=float(rec.get('unrest',0))
            rec['unrest']=round(max(0,min(100,current+(target-current)/60)),3)
            if p in self.rebellions:continue
            progress=self.rebel_progress.get(p,0.)
            progress=max(0,progress+(current-55)/45) if current>=55 else max(0,progress-1)
            self.rebel_progress[p]=progress
            if progress>=RULES['rebellion_threshold']:
                self.rebellions[p]=dict(owner=holder,start_day=day,army_id=None)
                self.rebel_progress[p]=0;events.append(('rebellion',p,holder))
        for leader in self.leaders.values():
            if day>=leader['until_day']:leader['retired']=True
        self.assignments={army:key for army,key in self.assignments.items() if key in self.leaders and not self.leaders[key]['retired']}
        return events

    def monthly(self,owner,month,treasury,budget,stocks=None,development=0,goods_availability=None):
        receipt=f'estates:{month}:{owner}'
        if receipt in self.receipts:return
        self.receipts[receipt]=True
        from core.estate_goods import active_kinds,shortage
        active=active_kinds(self,owner,RULES)
        def goods_penalty(estate,kind):
            state=goods_availability(owner,kind) if goods_availability else shortage(kind,stocks or {},development,RULES);estate['goods_shortage']=state
            return state['penalty']
        for name,estate in self.estates.setdefault(str(owner),copy.deepcopy(RULES['estates'])).items():
            # Crown loyalty represents household members' loyalty to the ruler.
            # Household relationships and their effects will be expanded later.
            if name=='crown' or name not in active:continue
            target=50-(max(0,budget.get('taxation',50)-50)*.3 if name in ('commoners','burghers') else 0)
            if name=='clergy':target+=budget.get('cultural',25)*.15
            estate['loyalty']=round(max(0,min(100,estate['loyalty']+(target-estate['loyalty'])*.15-goods_penalty(estate,name))),2)
        for estate in self.foreign_estates.get(str(owner),{}).values():
            if not culture_policy.active_foreign(self,owner,estate):continue
            kind=estate['type'];target=50-(max(0,budget.get('taxation',50)-50)*.3 if kind in ('commoners','burghers') else 0)
            if kind=='clergy':target+=budget.get('cultural',25)*.15
            estate['loyalty']=round(max(0,min(100,estate['loyalty']+(target-estate['loyalty'])*.15-goods_penalty(estate,kind))),2)
        upkeep=sum(RULES['general_monthly_upkeep'] for leader in self.leaders.values() if leader['owner']==owner and not leader['retired'])
        treasury[str(owner)]=treasury.get(str(owner),0)-upkeep
        self.tradition[str(owner)]=round(max(0,self.tradition.get(str(owner),0)-.5),3)
        # Bound history independently of campaign length.
        prefix_month=month-2
        self.receipts={k:v for k,v in self.receipts.items() if int(k.split(':')[1])>=prefix_month}

    def hire(self,owner,day,treasury,roll):
        if treasury.get(str(owner),0)<RULES['general_cost']:return False,'Insufficient treasury.'
        treasury[str(owner)]-=RULES['general_cost']
        key=f'general-{self.next_leader:05d}';self.next_leader+=1
        base=int(self.tradition.get(str(owner),0)//25)
        self.leaders[key]=dict(owner=owner,name=f'General {key[-5:]}',
            skills={stat:min(6,base+roll(0,2)) for stat in ('fire','shock','maneuver','siege')},
            hired_day=day,until_day=day+RULES['general_service_days'],retired=False)
        return True,key

    def assign(self,owner,army,leader,registry):
        record=registry.records.get(army);general=self.leaders.get(leader)
        if (record is None or record.owner!=owner or record.status not in ('stationed','visiting') or
                general is None or general['owner']!=owner or general['retired']):
            return False,'Choose your available general and a stationary army.'
        self.assignments={a:g for a,g in self.assignments.items() if g!=leader}
        self.assignments[army]=leader
        return True,'General assigned.'

    def leader_for(self,army):
        leader=self.leaders.get(self.assignments.get(army))
        return leader['skills'] if leader and not leader['retired'] else dict.fromkeys(('fire','shock','maneuver','siege'),0)

    def to_payload(self):
        return copy.deepcopy(dict(schema=1,**self.__dict__))

    @classmethod
    def from_payload(cls,data,players,provinces):
        if not isinstance(data,dict) or data.get('schema')!=1:raise ValueError('Invalid nation systems schema')
        result=cls(players)
        for name in result.__dict__:
            if name=='nomadic' and name not in data:continue
            if name not in data or type(data[name]) is not type(getattr(result,name)):raise ValueError('Incomplete nation systems state')
            setattr(result,name,copy.deepcopy(data[name]))
        valid={str(i) for i in range(players)}
        if set(result.estates)!=valid or set(result.tradition)!=valid:raise ValueError('Invalid nation identities')
        for subject,c in result.subjects.items():
            if subject not in valid or str(c['overlord']) not in valid or c['kind'] not in ('vassal','tributary'):raise ValueError('Invalid subject')
            if int(subject)==c['overlord']:raise ValueError('Self subject')
            result.root(int(subject))
        if len(set(result.nomadic))!=len(result.nomadic) or any(k not in valid for k in result.nomadic):raise ValueError('Invalid nomadic nation')
        for states in result.estates.values():
            if 'clansmen' not in states:states['clansmen']=copy.deepcopy(RULES['estates']['clansmen'])
            if set(states)!=set(RULES['estates']):raise ValueError('Invalid estate catalog')
            for estate in states.values():
                if any(type(estate.get(k)) not in (int,float) or not math.isfinite(estate[k]) or not 0<=estate[k]<=100 for k in ('power','loyalty')):raise ValueError('Invalid estate values')
        for value in result.tradition.values():
            if type(value) not in (int,float) or not math.isfinite(value) or not 0<=value<=100:raise ValueError('Invalid tradition')
        for job in result.projects.values():
            if job['province'] not in provinces or str(job['owner']) not in valid or job['kind'] not in ('claim','core') or not 0<=job['progress']<job['required_days']:raise ValueError('Invalid project')
            if (type(job['progress']) is not int or type(job['start_day']) is not int or job['start_day']<1 or
                    type(job['required_days']) is not int or job['required_days'] not in (3,RULES['claim_days' if job['kind']=='claim' else 'coring_days'],RULES['testing_project_timers']['claim_days' if job['kind']=='claim' else 'coring_days'])):raise ValueError('Invalid project clock')
            duration=RULES['claim_days' if job['kind']=='claim' else 'coring_days']
            job['required_days']=duration;job['progress']=min(job['progress'],duration-1)
        for leader in result.leaders.values():
            if str(leader['owner']) not in valid or type(leader['retired']) is not bool or set(leader['skills'])!={'fire','shock','maneuver','siege'} or any(type(v) is not int or not 0<=v<=6 for v in leader['skills'].values()):raise ValueError('Invalid general')
            if (not isinstance(leader.get('name'),str) or type(leader.get('hired_day')) is not int or
                    type(leader.get('until_day')) is not int or leader['hired_day']<1 or leader['until_day']<=leader['hired_day']):raise ValueError('Invalid general service')
        if any(key not in result.leaders for key in result.assignments.values()):raise ValueError('Unknown general assignment')
        if len(set(result.assignments.values()))!=len(result.assignments):raise ValueError('General assigned twice')
        if result.last_day<0 or result.next_leader<1 or result.rebellions.keys()-set(provinces):raise ValueError('Invalid nation clock/rebellion')
        for rebellion in result.rebellions.values():
            if (str(rebellion.get('owner')) not in valid or type(rebellion.get('start_day')) is not int or
                    rebellion['start_day']<1 or not isinstance(rebellion.get('army_id'),str)):raise ValueError('Invalid rebellion')
        for p,value in result.rebel_progress.items():
            if p not in provinces or type(value) not in (int,float) or not math.isfinite(value) or value<0:raise ValueError('Invalid rebellion progress')
        for receipt in result.receipts:
            fields=receipt.split(':')
            if len(fields)<3 or not fields[1].isdigit():raise ValueError('Invalid monthly receipt')
        culture_policy.validate(result,players,RULES)
        return result
