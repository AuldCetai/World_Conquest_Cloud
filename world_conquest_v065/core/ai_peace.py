"""Deterministic AI peace preferences and three-day surrender observation."""
import copy
from core.peace_deals import empty_offer,preview
from core.goods_market import PRICES

def province_desire(owner,province,owners,neighbors,economy,capitals,stocks):
    r=economy.get(province,{});development=sum(r.get('development',{}).values());income=r.get('base_income',0)+sum(r.get('development',{}).values());good=r.get('resource','food')
    return (income*3+development*4+len(r.get('buildings',[]))*3+8*any(owners.get(n)==owner for n in neighbors.get(province,()))+20*int(capitals.get(owners.get(province))==province)+PRICES.get(good,1)*max(0,8-stocks.get(str(owner),{}).get(good,0))/8)

def build_ai_offer(winner,loser,neighbors,unconditional=False,**args):
    offer=empty_offer(winner,loser);owners=args['owners'];control=args['controllers'];score=args['score']
    choices=[p for p in owners if owners[p]==loser and (control.get(p)==winner or (unconditional and control.get(p)==loser))]
    choices.sort(key=lambda p:(-province_desire(winner,p,owners,neighbors,args['economy'],args['capitals'],args['stocks']),p))
    for p in choices:
        terms=offer['concessions'][str(loser)];terms['provinces'].append(p)
        if not preview(offer,unconditional=unconditional,**args)['accepted']:terms['provinces'].pop()
    # Fractional treasuries are valid; treaty gold remains whole ducats.
    money=max(0,args['treasury'].get(str(loser),0));gold=min(int(money//4),max(0,int(score)*2))
    offer['concessions'][str(loser)]['gold']=gold
    while gold and not preview(offer,unconditional=unconditional,**args)['accepted']:
        gold=max(0,gold-5);offer['concessions'][str(loser)]['gold']=gold
    return offer if preview(offer,unconditional=unconditional,**args)['accepted'] else None

class PeaceAI:
    def __init__(self):self.last_turn=-1;self.defeated_since={};self.surrenders={}
    def observe(self,turn,ai_players,men,capitals,controllers,at_war):
        if self.last_turn==turn:return []
        self.last_turn=turn;new=[]
        for owner in ai_players:
            capital=capitals.get(owner);captor=controllers.get(capital)
            if str(owner) in self.surrenders:
                if not at_war(owner,self.surrenders[str(owner)]['victor']):self.surrenders.pop(str(owner),None);self.defeated_since.pop(str(owner),None)
                else:continue
            if men(owner)>0 or capital is None or captor is None or captor==owner or not at_war(owner,captor):self.defeated_since.pop(str(owner),None);continue
            record=self.defeated_since.get(str(owner))
            if not record or record['victor']!=captor:record=dict(victor=captor,since=turn);self.defeated_since[str(owner)]=record
            if turn-record['since']>=3:
                surrender=dict(victor=captor,turn=turn);self.surrenders[str(owner)]=surrender;new.append((captor,owner))
        return new
    def unconditional(self,a,b):return self.surrenders.get(str(b),{}).get('victor')==a
    def to_payload(self):return copy.deepcopy(dict(schema=1,last_turn=self.last_turn,defeated_since=self.defeated_since,surrenders=self.surrenders))
    @classmethod
    def from_payload(cls,payload,count):
        state=cls()
        if payload is None:return state
        if not isinstance(payload,dict) or payload.get('schema')!=1 or type(payload.get('last_turn')) is not int or payload['last_turn']< -1:raise ValueError('Invalid AI peace clock')
        for field,timekey in (('defeated_since','since'),('surrenders','turn')):
            records=payload.get(field)
            if not isinstance(records,dict):raise ValueError('Invalid AI surrender records')
            for owner,r in records.items():
                if not isinstance(owner,str) or not owner.isdigit() or not 0<=int(owner)<count or not isinstance(r,dict) or type(r.get('victor')) is not int or not 0<=r['victor']<count or r['victor']==int(owner) or type(r.get(timekey)) is not int or not 0<=r[timekey]<=payload['last_turn']:raise ValueError('Invalid AI surrender')
            setattr(state,field,copy.deepcopy(records))
        state.last_turn=payload['last_turn'];return state
