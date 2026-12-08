"""Live-state adapter; confirmation and AI use the same read-only planner."""
from core.war_declaration import WarPlanner, RULES
from core.regiments import army_men


class WarDiplomacy:
    def __init__(self, env): self.e=env

    def planner(self):
        e=self.e; owned=e.get('owned_by')
        if owned is None:
            buckets={}
            for province, owner in e['territory_owner'].items(): buckets.setdefault(owner,[]).append(province)
            owned=lambda owner:buckets.get(owner,())
        players={o for o,name in enumerate(e['PLAYER_NAMES']) if name!='Neutral' and owned(o)}
        strength={}
        registry=e.get('ARMY_REGISTRY')
        if registry:
            for army in registry.records.values():
                if army.status in ('merged','disbanded'): continue
                strength[army.owner]=strength.get(army.owner,0)+sum(r['men']*(.5+.5*max(0,min(1,r.get('morale',1))))*(.5+.5*max(0,min(1,r.get('fortitude',1)))) for r in army.regiments)
        else:
            for p,n in e.get('armies',{}).items():
                owner=e['territory_owner'].get(p); strength[owner]=strength.get(owner,0)+n*200
        capital=lambda owner:e['country_capital'](owner)[1] if e.get('country_capital') else next(iter(owned(owner)),None)
        return WarPlanner(e['NATION_SYSTEMS'],players,owned,e['relation_between'],e['truce_active'],
            e.get('non_aggression_active',lambda a,b:False),e.get('opinion_between',lambda a,b:0),
            e['LOCATION_TITLES'],e['_nation_tag'],e['turn_number'],capital,
            {o:e.get('PRIMARY_RELIGIONS',{}).get(str(o)) for o in players},strength,
            e.get('player_stability',{}),getattr(e.get('WAR_CAMPAIGN'),'exhaustion',{}),
            lambda p:sum(e.get('territory_economy',{}).get(p,{}).get('development',{}).values()))

    def preview(self,a,b,cb=None,goal=None,allies=()):
        return self.planner().preview(a,b,cb,goal,allies,self.e['STABILITY_WAR_PENALTY'])

    def declare(self,a,b,cb=None,goal=None,allies=None):
        e=self.e; planner=self.planner()
        plan=planner.preview(a,b,cb,goal,(),e['STABILITY_WAR_PENALTY'])
        if plan['valid']:
            selected=tuple(k for k,v in plan['calls'].items() if not v) if allies is None else tuple(allies)
            plan=planner.preview(a,b,cb,goal,selected,e['STABILITY_WAR_PENALTY'])
        if not plan['valid']: e['log'](plan['reason']); return False
        pairs=[(x,y) for x in plan['attackers'] for y in plan['defenders'] if e['relation_between'](x,y)!='war']
        declaration=dict(id=f"{e['turn_number']}:{a}:{b}",attacker=a,defender=plan['defender'],target=b,
            attackers=plan['attackers'],defenders=plan['defenders'],
            cb=plan['cb'],goal=list(plan['goal']))
        if e.get('WAR_CAMPAIGN'):e['WAR_CAMPAIGN'].declarations[declaration['id']]=declaration
        e['_SUBJECT_WAR_PROPAGATING']=True
        try:
            for x,y in pairs:
                e['treaty_record'](x,y)['non_aggression_until']=0
                e['set_relation'](x,y,'war')
                campaign=e.get('WAR_CAMPAIGN')
                if campaign:
                    war=campaign.begin(x,y,e['turn_number'])
                    war.update(leader=x,objective=plan['goal'][1],objective_kind=plan['goal'][0],declaration_id=declaration['id'])
                e.setdefault('war_goals',{})[f'{min(x,y)}:{max(x,y)}']={str(x):RULES['types'][plan['cb']]['name'],str(y):'Defend'}
        finally: e['_SUBJECT_WAR_PROPAGATING']=False
        if e.get('WAR_CAMPAIGN'):e['WAR_CAMPAIGN'].prune_declarations()
        e['change_stability'](a,-plan['cost'],RULES['types'][plan['cb']]['name'])
        e['log'](f"War declared: {e['PLAYER_NAMES'][a]} vs {e['PLAYER_NAMES'][b]}; {RULES['types'][plan['cb']]['name']}; stability -{plan['cost']}. Participants: "+
                 ', '.join(e['PLAYER_NAMES'][p] for p in plan['attackers'])+' vs '+', '.join(e['PLAYER_NAMES'][p] for p in plan['defenders']))
        return True

    def ai_choice(self,owner,candidates):
        e=self.e; planner=self.planner(); best=None
        # One read-only decision only. Confirmation creates a fresh live planner.
        from functools import cache
        for name in ('relation','truce','pact','opinion','options','defender','capitals','development'):
            setattr(planner,name,cache(getattr(planner,name)))
        callbacks={name:getattr(planner,name) for name in ('relation','truce','pact','opinion','options','defender','capitals','development')}
        # Clear read-only memo cycles immediately, rather than leaving large
        # bound-method caches for a later GUI-thread garbage-collection spike.
        try:return self._ai_choice(planner,owner,candidates)
        finally:
            for name,callback in callbacks.items():
                callback.cache_clear()
                if hasattr(type(planner),name):delattr(planner,name)
    def _ai_choice(self,planner,owner,candidates):
        e=self.e;best=None
        for target in sorted(candidates):
            if planner.pact(owner,target): continue
            options=planner.options(owner,target)
            if not options: continue
            cb=next(iter(options)); goal=max(options[cb]['goals'],key=lambda g:(planner.development(g[1]) if g[1] else 0,str(g)))
            plan=planner.preview(owner,target,cb,goal,(),e['STABILITY_WAR_PENALTY'])
            if not plan['valid']: continue
            allies=tuple(k for k,v in plan['calls'].items() if not v)
            if allies:plan=planner.preview(owner,target,cb,goal,allies,e['STABILITY_WAR_PENALTY'])
            if not plan['valid']: continue
            committed={p for p in planner.players-set(plan['defenders']) if any(planner.relation(a,p)=='war' for a in plan['attackers'])}
            plan=dict(plan,defense_strength=plan['defense_strength']+.75*sum(planner.strength.get(p,0) for p in committed))
            threshold={'Easy':1.35,'Normal':1.15,'Hard':.95}.get(e.get('AI_DIFFICULTY'),1.15)
            if plan['attack_strength']<max(200,plan['defense_strength'])*threshold: continue
            if planner.stability.get(str(owner),50)-plan['cost']<10 or planner.exhaustion.get(str(owner),0)>=75: continue
            score=planner.desire(plan)
            if score>=RULES['ai']['minimum_score'] and (best is None or score>best[0]): best=(score,plan,allies)
        return best
