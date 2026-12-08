"""Read-only war planning. No RNG, GUI, mutation or retained campaign caches."""
import json
from pathlib import Path

RULES = json.loads((Path(__file__).resolve().parents[1] / 'data/content/casus_belli.json').read_text())


class WarPlanner:
    def __init__(self, system, players, owned, relation, truce, pact, opinion, titles, tag,
                 day, capitals, religions, strength, stability, exhaustion, development):
        self.system=system; self.players=set(players); self.owned=owned; self.relation=relation
        self.truce=truce; self.pact=pact; self.opinion=opinion; self.titles=titles; self.tag=tag
        self.day=day; self.capitals=capitals; self.religions=religions; self.strength=strength
        self.stability=stability; self.exhaustion=exhaustion; self.development=development

    def group(self, owner): return self.system.war_participants(owner) & self.players

    def defender(self, owner):
        while self.system.subjects.get(str(owner),{}).get('kind')=='vassal':
            owner=self.system.subjects[str(owner)]['overlord']
        return owner

    def options(self, attacker, target):
        provinces=sorted(p for owner in self.group(self.defender(target)) for p in self.owned(owner)); result={}
        for key, rule in RULES['types'].items():
            choices=provinces
            if rule.get('title'):
                choices=[p for p in provinces if self.tag(attacker) in self.titles.active(p,rule['title'],self.day)]
                if not choices: continue
            if key=='religious':
                a=self.religions.get(attacker); b=self.religions.get(target)
                if not a or not b or 'Unknown' in (a,b) or a==b or self.opinion(attacker,target)>0: continue
            if key=='humiliation' and self.opinion(attacker,target)>-50: continue
            goals=[]
            for goal in rule['goals']:
                if goal=='province': goals.extend(('province',p) for p in choices)
                elif goal=='capital':
                    capital=self.capitals(target)
                    if capital in provinces: goals.append(('capital',capital))
                else: goals.append(('battles',None))
            if goals: result[key]=dict(rule,goals=goals)
        return result

    def ally_reason(self, ally, leader, opponents, defensive=False):
        if ally not in self.players: return 'Eliminated or inactive'
        if self.system.subjects.get(str(ally),{}).get('kind')=='vassal': return 'Called by its overlord only'
        group=self.group(ally)
        if group & opponents: return 'Conflicting allegiance'
        if any(self.pact(ally,p) for p in opponents) and not defensive: return 'Non-aggression pact'
        if any(self.truce(x,y) for x in group for y in opponents): return 'Active truce'
        if any(self.relation(x,y)=='alliance' for x in group for y in opponents): return 'Allied to opposing side'
        own=sum(self.strength.get(p,0) for p in group|self.group(leader))
        enemy=sum(self.strength.get(p,0) for p in opponents)
        score=35+(25 if defensive else 0)+self.opinion(ally,leader)*.2
        score+=20*min(2.,own/max(200,enemy))-self.exhaustion.get(str(ally),0)*.5
        return '' if score>=RULES['ai']['ally_accept_score'] else 'Unwilling: opinion, exhaustion or military risk'

    def preview(self, attacker, target, cb=None, goal=None, allies=(), base_cost=15):
        result=dict(valid=False,reason='',attacker=attacker,target=target,attackers=[],defenders=[],calls={},defensive_calls={})
        def reject(reason): result['reason']=reason; return result
        if attacker not in self.players or target not in self.players or attacker==target: return reject('Choose two active nations.')
        if self.system.root(attacker)==self.system.root(target): return reject('Cannot attack your subject hierarchy.')
        if self.system.subjects.get(str(attacker),{}).get('kind')=='vassal': return reject('A vassal cannot declare an independent war.')
        if self.relation(attacker,target)=='war': return reject('Already at war.')
        defender=self.defender(target); attack=self.group(attacker); defense=self.group(defender)
        if defender not in self.players:return reject('The defending overlord is inactive.')
        if not attack or not defense: return reject('A war leader has no land.')
        for ally in sorted(self.players-defense-attack):
            if self.relation(defender,ally)=='alliance':
                reason=self.ally_reason(ally,defender,attack,True)
                if not reason and any(self.relation(x,y)=='war' for x in self.group(ally) for y in defense): reason='At war with a defending participant'
                result['defensive_calls'][ally]=reason
                if not reason: defense.update(self.group(ally))
        for ally in sorted(self.players-attack-defense):
            if self.relation(attacker,ally)=='alliance':
                reason=self.ally_reason(ally,attacker,defense)
                if not reason and any(self.relation(x,y)=='war' for x in self.group(ally) for y in attack): reason='At war with an attacking participant'
                result['calls'][ally]=reason
        for ally in allies:
            if ally not in result['calls'] or result['calls'][ally]: return reject('A selected ally cannot join this war.')
            attack.update(self.group(ally))
        if attack & defense: return reject('Conflicting sides.')
        if any(self.relation(x,y)=='war' for group in (attack,defense) for x in group for y in group if x!=y): return reject('Participants on one side are already enemies.')
        if any(self.truce(x,y) for x in attack for y in defense): return reject('An active participant truce prevents this war.')
        options=self.options(attacker,target)
        if not options: return reject('No available war goal.')
        cb=cb or next(iter(options))
        if cb not in options: return reject('This casus belli is no longer valid.')
        goal=tuple(goal) if goal is not None else options[cb]['goals'][0]
        if goal not in options[cb]['goals']: return reject('This war goal is no longer valid.')
        pact_cost=5 if any(self.pact(attacker,p) for p in defense) else 0
        cost=max(0,base_cost+options[cb]['stability_extra'])+pact_cost
        result.update(valid=True,defender=defender,attackers=sorted(attack),defenders=sorted(defense),
            cb=cb,goal=goal,options=options,cost=cost,pact_cost=pact_cost,
            breaking_alliance=self.relation(attacker,target)=='alliance',
            attack_strength=sum(self.strength.get(p,0) for p in attack),
            defense_strength=sum(self.strength.get(p,0) for p in defense))
        return result

    def desire(self, plan):
        if not plan['valid']: return -1000.
        a=plan['attacker']; w=RULES['ai']; ratio=plan['attack_strength']/max(200,plan['defense_strength'])
        existing=sum(self.relation(a,p)=='war' for p in self.players if p!=a)
        province=plan['goal'][1]; value=self.development(province) if province else 0
        return ((ratio-1)*w['strength_weight'] + (plan['cb'] in ('conquest','reconquest'))*w['title_weight']
                +min(1,value/30)*w['development_weight'] +self.stability.get(str(a),50)/100*w['stability_weight']
                -self.exhaustion.get(str(a),0)/100*w['exhaustion_weight']-existing*w['existing_war_weight']
                -plan['cost']/100)
