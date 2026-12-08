"""Bounded bilateral war scores, contributions, monthly objectives and exhaustion."""
import copy,math
from core.war_declaration import RULES

class WarCampaign:
    def __init__(self):self.wars={};self.exhaustion={};self.last_turn=0;self.declarations={}
    @staticmethod
    def key(a,b):return ':'.join(map(str,sorted((int(a),int(b)))))
    def begin(self,a,b,turn,objective=None):
        key=self.key(a,b)
        if key not in self.wars or not self.wars[key]['active']:
            self.wars[key]=dict(sides=sorted((a,b)),leader=a,objective=objective,start_turn=turn,last_turn=0,
                active=True,components=dict(battles=0.,occupation=0.,capitals=0.,sieges=0.,objective=0.),
                contributions={str(a):dict(casualties=0.,men_lost=0.,occupations=0),str(b):dict(casualties=0.,men_lost=0.,occupations=0)},receipts=[])
        return self.wars[key]
    def finish(self,a,b):
        if self.key(a,b) in self.wars:self.wars[self.key(a,b)]['active']=False
    def adjust(self,a,b,amount,turn,kind='battles',receipt=None):
        war=self.begin(a,b,turn)
        if receipt is not None:
            receipt=f'{turn}:{a}:{b}:{kind}:{receipt}'
            if receipt in war['receipts']:return
            war['receipts']=(war['receipts']+[receipt])[-1000:]
        sign=1 if a==war['sides'][0] else -1
        limit=40 if kind=='battles' else 15
        war['components'][kind]=max(-limit,min(limit,war['components'].get(kind,0)+sign*amount))
        if kind=='battles':
            war['contributions'][str(a)]['casualties']+=max(0,amount*100)
            war['contributions'][str(b)]['men_lost']+=max(0,amount*100)
    def score(self,a,b):
        war=self.wars.get(self.key(a,b))
        if not war or not war['active']:return 0.
        result=max(-100.,min(100.,sum(war['components'].values())))
        return result if a==war['sides'][0] else -result
    def breakdown(self,a,b):
        war=self.wars.get(self.key(a,b))
        if not war:return {}
        sign=1 if a==war['sides'][0] else -1
        return {k:round(v*sign,2) for k,v in war['components'].items()}
    def update(self,turn,relations,owners,controllers,economy,capitals,casualties=None,month=None):
        active=set()
        fighting=[]
        for key,status in relations.items():
            if status=='war':fighting.append((key,status))
            elif key in self.wars:self.wars[key]['active']=False
        if not fighting:
            if self.last_turn!=turn:
                for key,value in self.exhaustion.items():
                    self.exhaustion[key]=max(0,min(100,value-.2+(casualties or {}).get(int(key),0)*.002))
                self.last_turn=turn
            return
        # Invocation-local province aggregates: avoid rescanning the whole map
        # for every bilateral war and again for each nation's exhaustion.
        totals={};weights={};counts={};land_counts={}
        for p,owner in owners.items():
            controller=controllers.get(p);weight=1+sum(economy.get(p,{}).get('development',{}).values())
            totals[owner]=totals.get(owner,0)+weight
            weights[owner,controller]=weights.get((owner,controller),0)+weight
            counts[owner,controller]=counts.get((owner,controller),0)+1
            land_counts[owner]=land_counts.get(owner,0)+1
        group_battles={}
        for war in self.wars.values():
            declaration=self.declaration_for(war)
            if war['active'] and declaration and relations.get(self.key(*war['sides']))=='war':
                sign=1 if war['leader']==war['sides'][0] else -1
                key=declaration['id'];group_battles[key]=group_battles.get(key,0)+war['components']['battles']*sign
        for key,status in sorted(fighting):
            a,b=map(int,key.split(':'));active.update((a,b))
            war=self.begin(a,b,turn,capitals.get(b));c=war['components']
            if war['last_turn']==turn:continue
            war['last_turn']=turn
            def occupied(victim,occupier):
                return 30*weights.get((victim,occupier),0)/max(1,totals.get(victim,0))
            c['occupation']=occupied(b,a)-occupied(a,b)
            c['capitals']=10*int(controllers.get(capitals.get(b))==a)-10*int(controllers.get(capitals.get(a))==b)
            leader=war['leader'];other=b if leader==a else a;objective=war.get('objective')
            sign=1 if leader==a else -1
            current=c['objective']*sign
            declaration=self.declaration_for(war);first=declaration.get('attackers',[leader]);second=declaration.get('defenders',[other])
            battles=group_battles.get(declaration.get('id'),c['battles']*sign)
            battle_goal=war.get('objective_kind')=='battles'
            objective_month=turn//30 if month is None else month
            previous_month=war.get('objective_month',objective_month)
            if objective_month>previous_month:
                gain=RULES['objective_scoring']['monthly_gain'];cap=RULES['objective_scoring']['cap']
                if (battle_goal and battles>0) or (objective and controllers.get(objective) in first):current=min(cap,current+gain)
                elif ((battle_goal and battles<0) or (objective and controllers.get(objective) in second)) and turn-war['start_turn']>=30:current=max(-cap,current-gain)
            war['objective_month']=max(previous_month,objective_month)
            c['objective']=sign*current
            for owner,victim in ((a,b),(b,a)):war['contributions'][str(owner)]['occupations']=counts.get((victim,owner),0)
        if self.last_turn!=turn:
            for owner in set(map(int,self.exhaustion))|active:
                key=str(owner);loss=(casualties or {}).get(owner,0)
                occupied=(land_counts.get(owner,0)-counts.get((owner,owner),0))/max(1,land_counts.get(owner,0))
                self.exhaustion[key]=max(0,min(100,self.exhaustion.get(key,0)+(.05+.15*occupied if owner in active else -.2)+loss*.002))
            self.last_turn=turn
    def declaration_for(self,war):return self.declarations.get(war.get('declaration_id'),{})
    def prune_declarations(self):
        referenced={war.get('declaration_id') for war in self.wars.values()}
        self.declarations={key:d for key,d in self.declarations.items() if key in referenced}
    def to_payload(self):
        referenced={war.get('declaration_id') for war in self.wars.values()}
        return copy.deepcopy(dict(schema_version=2,wars=self.wars,exhaustion=self.exhaustion,last_turn=self.last_turn,
            declarations={key:d for key,d in self.declarations.items() if key in referenced}))
    @classmethod
    def from_payload(cls,data,territories,players):
        result=cls()
        if data is None:return result
        if not isinstance(data,dict) or data.get('schema_version') not in (1,2):raise ValueError('Invalid war campaign')
        if type(data.get('last_turn')) is not int or data['last_turn']<0:raise ValueError('Invalid war turn')
        if not isinstance(data.get('wars'),dict) or not isinstance(data.get('exhaustion'),dict):raise ValueError('Invalid war records')
        for k,v in data['exhaustion'].items():
            if k not in {str(i) for i in range(players)} or type(v) not in (int,float) or not math.isfinite(v) or not 0<=v<=100:raise ValueError('Invalid war exhaustion')
        declarations=data.get('declarations',{})
        if not isinstance(declarations,dict):raise ValueError('Invalid declarations')
        from core.war_declaration import RULES
        for key,d in declarations.items():
            if not isinstance(d,dict) or not isinstance(key,str) or not key or d.get('id')!=key or d.get('cb') not in RULES['types']:raise ValueError('Invalid declaration')
            for side in ('attackers','defenders'):
                values=d.get(side)
                if not isinstance(values,list) or not values or any(type(v) is not int or not 0<=v<players for v in values) or values!=sorted(set(values)):raise ValueError('Invalid coalition')
            if set(d['attackers'])&set(d['defenders']) or d.get('attacker') not in d['attackers'] or d.get('defender') not in d['defenders'] or d.get('target') not in d['defenders']:raise ValueError('Invalid war leaders')
            goal=d.get('goal')
            if not isinstance(goal,list) or len(goal)!=2 or goal[0] not in RULES['types'][d['cb']]['goals'] or goal[1] not in (*territories,None) or (goal[0]=='battles' and goal[1] is not None) or (goal[0]!='battles' and goal[1] is None):raise ValueError('Invalid declaration goal')
        for key,war in data['wars'].items():
            if not isinstance(war,dict) or not isinstance(war.get('sides'),list) or len(war['sides'])!=2 or any(type(i) is not int or not 0<=i<players for i in war['sides']) or war['sides'][0]>=war['sides'][1]:raise ValueError('Invalid war sides')
            if key!=cls.key(*war['sides']) or war.get('leader') not in war['sides'] or war.get('objective') not in (*territories,None):raise ValueError('Invalid war goal')
            if war.get('objective_kind','province') not in ('province','capital','battles'):raise ValueError('Invalid objective kind')
            if 'declaration_id' in war:
                identifier=war['declaration_id']
                if not isinstance(identifier,str) or identifier not in declarations:raise ValueError('Unknown declaration')
                d=declarations[identifier];opponent=next(p for p in war['sides'] if p!=war['leader'])
                if war['leader'] not in d['attackers'] or opponent not in d['defenders']:raise ValueError('War outside coalition')
                if d['goal']!=[war.get('objective_kind'),war.get('objective')]:raise ValueError('Invalid coalition objective')
            ledger=war.get('presentation_battle_losses',{})
            if not isinstance(ledger,dict) or any(not isinstance(key,str) or not isinstance(losses,dict) or any(str(owner) not in {str(n) for n in range(players)} or type(loss) is not int or loss<0 for owner,loss in losses.items()) for key,losses in ledger.items()):raise ValueError('Invalid presentation battle losses')
            if 'objective_month' in war and (type(war['objective_month']) is not int or war['objective_month']<0):raise ValueError('Invalid objective month')
            if type(war.get('active')) is not bool or any(type(war.get(n)) is not int or war[n]<0 for n in ('start_turn','last_turn')):raise ValueError('Invalid war clock')
            if set(war.get('components',{}))!={'battles','occupation','capitals','sieges','objective'} or any(type(v) not in (int,float) or not math.isfinite(v) or abs(v)>100 for v in war['components'].values()):raise ValueError('Invalid war score')
            if not isinstance(war.get('contributions'),dict) or not isinstance(war.get('receipts'),list) or any(not isinstance(r,str) for r in war['receipts']):raise ValueError('Invalid war contributions')
            if set(war['contributions'])!={str(i) for i in war['sides']}:raise ValueError('Invalid contributors')
            for contribution in war['contributions'].values():
                if not isinstance(contribution,dict) or set(contribution)!={'casualties','men_lost','occupations'} or any(type(v) not in (int,float) or not math.isfinite(v) or v<0 for v in contribution.values()):raise ValueError('Invalid contribution values')
        result.declarations=copy.deepcopy(declarations);result.wars=copy.deepcopy(data['wars']);result.exhaustion=copy.deepcopy(data['exhaustion']);result.last_turn=data['last_turn'];return result
