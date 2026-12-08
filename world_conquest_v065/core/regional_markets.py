"""Conserved regional commodity ledgers, market centres and finite transfers."""
import copy
from collections import deque
from core.goods_market import PRICES,RECIPES,RESERVES,NATURAL_GOODS
from core.nation_systems import RULES as NATION_RULES
import math

def allocation(total,weights):
    if not weights:return {}
    weight_total=sum(weights.values())
    denominator=weight_total or len(weights)
    raw={k:total*(v if weight_total else 1)/denominator for k,v in weights.items()}
    out={k:int(v) for k,v in raw.items()}
    for key in sorted(raw,key=lambda k:(-(raw[k]-out[k]),str(k)))[:total-sum(out.values())]:out[key]+=1
    return out

class MarketSystem:
    def __init__(self):self.markets={};self.assignment={};self.next_id=1;self.preferred={};self._key=None;self.listings={};self.next_listing_id=1;self.production_carries={};self.centre_definitions=None;self.assignment_overrides={};self.hubs={};self._catchment_key=None
    def rebuild(self,territories,neighbors,owners,controllers,economy,capitals,accounts,impassable=(),transit_only=()):
        for _ in self.rebuild_steps(territories,neighbors,owners,controllers,economy,capitals,accounts,impassable,transit_only):pass
    def rebuild_steps(self,*args):
        # Publish one complete replacement, never a partially rebuilt ledger.
        candidate=copy.copy(self);candidate.listings=copy.deepcopy(self.listings)
        yield from candidate._build_steps(*args)
        self.__dict__.update(candidate.__dict__)
    def _build_steps(self,territories,neighbors,owners,controllers,economy,capitals,accounts,impassable=(),transit_only=()):
        # Rebuild reads the previous ledger; all replacement records are fresh.
        old=self.markets;groups=[];group_hubs={}
        if self.centre_definitions is not None:
            from core.market_geography import catchments
            geo_key=(id(territories),id(neighbors),frozenset(impassable),repr(self.centre_definitions))
            if self._catchment_key!=geo_key:
                self.hubs,self._catchment_assignment=catchments(self.centre_definitions,territories,neighbors,set(impassable));self._catchment_key=geo_key
            assigned=dict(self._catchment_assignment)
            for p,hub in self.assignment_overrides.items():
                if hub is None:assigned.pop(p,None)
                elif p in territories and p not in impassable and hub in self.hubs and territories[p][2] not in ('Sea Zone','Ocean'):assigned[p]=hub
            partitions={}
            for index,(p,hub) in enumerate(assigned.items()):
                if index%128==0:yield ("market_partition",index)
                if p in transit_only or owners.get(p)!=controllers.get(p):continue
                partitions.setdefault((owners[p],hub),[]).append(p)
            for (owner,hub),provinces in sorted(partitions.items()):
                groups.append((owner,sorted(provinces)));group_hubs[(owner,tuple(sorted(provinces)))]=hub
        else:
            remaining={p for p,r in territories.items() if p not in impassable and p not in transit_only and r[2] not in ('Sea Zone','Ocean') and owners.get(p)==controllers.get(p)}
            while remaining:
                first=min(remaining);owner=owners[first];component={first};remaining.remove(first);queue=deque([first])
                while queue:
                    for n in neighbors.get(queue.popleft(),()):
                        if n in remaining and owners.get(n)==owner:remaining.remove(n);component.add(n);queue.append(n)
                groups.append((owner,sorted(component)))
        for owner in map(int,accounts):
            if not any(o==owner for o,_ in groups):groups.append((owner,[]))
        markets={};assignment={}
        old_by_owner={}
        for market in old.values():old_by_owner.setdefault(market['owner'],[]).append(market)
        for index,(owner,provinces) in enumerate(groups):
            if index%16==0:yield ("market_records",index)
            built=[p for p in provinces if 'Market' in economy.get(p,{}).get('buildings',[])]
            preferences=[p for p in self.preferred.get(str(owner),[]) if p in provinces and p in built]
            previous=[m['centre'] for m in old_by_owner.get(owner,()) if m['centre'] in provinces]
            centre=(preferences or built or ([capitals[owner]] if capitals.get(owner) in provinces else []) or previous or provinces or [None])[0]
            hub=group_hubs.get((owner,tuple(provinces)))
            if hub is not None:centre=self.hubs[hub]['province']
            prior=next((m for m in old_by_owner.get(owner,()) if m['centre']==centre),None)
            if prior:key=prior['id']
            else:
                key=f'market-{self.next_id:06d}'
                while key in old or key in markets:self.next_id+=1;key=f'market-{self.next_id:06d}'
                self.next_id+=1
            infra=economy.get(centre,{}).get('development',{}).get('Infrastructure',0)
            markets[key]=dict(id=key,owner=owner,centre=centre,provinces=provinces,stock={g:0 for g in PRICES},capacity=20+int(infra)*5+10*len(built),used=0,month=-1)
            if hub is not None:markets[key].update(hub=hub,name=self.hubs[hub]['name'])
            for p in provinces:assignment[p]=key
        # Repartition old stocks by surviving catchment overlap. Captured centres
        # evacuate goods to their original nation's remaining markets/reserve.
        new_by_owner={}
        for key,market in markets.items():new_by_owner.setdefault(market['owner'],[]).append((key,set(market['provinces'])))
        for index,old_market in enumerate(old.values()):
            if index%8==0:yield ("market_stocks",index)
            old_provinces=set(old_market['provinces'])
            choices={key:len(provinces & old_provinces) for key,provinces in new_by_owner.get(old_market['owner'],())}
            if not choices:continue
            if not any(choices.values()):choices={min(choices):1}
            for key,used in allocation(old_market['used'],choices).items():
                if choices.get(key,0)<=0:continue
                if old_market['month']>markets[key]['month']:markets[key]['month']=old_market['month'];markets[key]['used']=0
                if old_market['month']==markets[key]['month']:markets[key]['used']+=used
            for good,amount in old_market['stock'].items():
                if amount==0:continue
                for key,n in allocation(amount,choices).items():markets[key]['stock'][good]+=n
        self.markets=markets;self.assignment=assignment;self._index_hubs()
        self.sync(accounts)
    def owned(self,owner,active=False):return [m for m in self.markets.values() if m['owner']==owner and (not active or m['centre'] is not None)]
    def primary(self,owner):
        choices=self.owned(owner,True) or self.owned(owner)
        return max(choices,key=lambda m:(len(m['provinces']),m['id']))['id'] if choices else None
    def sync(self,accounts):
        """Reconcile national spending/event deltas; never duplicate regional stock."""
        # Invocation-local grouping, not a retained stock/revision cache. Read all
        # live market stocks so direct event/workshop writes remain observable.
        by_owner={}
        for market in self.markets.values():by_owner.setdefault(market['owner'],[]).append(market)
        for owner,stock in accounts.items():
            markets=by_owner.get(int(owner),())
            if not markets:continue
            if len(markets)==1:totals=markets[0]['stock']
            else:
                totals=dict.fromkeys(PRICES,0)
                for market in markets:
                    for good in PRICES:totals[good]+=market['stock'].get(good,0)
            if stock==totals:continue
            for good in PRICES:
                wanted=stock.get(good,0);delta=wanted-totals.get(good,0)
                if delta>0:
                    weights={m['id']:max(1,len(m['provinces'])) for m in markets}
                    for key,n in allocation(delta,weights).items():self.markets[key]['stock'][good]+=n
                elif delta<0:
                    due=-delta
                    for market in sorted(markets,key=lambda m:(-m['stock'][good],m['id'])):
                        n=min(due,market['stock'][good]);market['stock'][good]-=n;due-=n
        self.trim_listings()
    def project(self,accounts):
        totals={int(owner):dict.fromkeys(PRICES,0) for owner in accounts}
        for market in self.markets.values():
            stock=totals.get(market['owner'])
            if stock is not None:
                for good in PRICES:stock[good]+=market['stock'][good]
        for owner,stock in accounts.items():stock.update(totals[int(owner)])
    def produce(self,owner,province_yields,totals,accounts):
        carry=self.production_carries.setdefault(str(owner),{})
        for good,total in totals.items():
            exact=float(total)+carry.get(good,0.);whole=math.floor(exact+1e-9);carry[good]=max(0.,exact-whole)
            weights={}
            for p,yields in province_yields.items():
                key=self.assignment.get(p)
                if key in self.markets and self.markets[key]['owner']==owner:weights[key]=weights.get(key,0)+yields.get(good,0)
            weights={k:v for k,v in weights.items() if v>0} or {self.primary(owner):1}
            for key,n in allocation(whole,weights).items():
                if key is not None:self.markets[key]['stock'][good]+=n
        self.project(accounts)
    def _index_hubs(self):
        self._hub_members={}
        for key,m in self.markets.items():
            if m.get('hub') is not None:self._hub_members.setdefault(m['hub'],[]).append(key)
    def price(self,key,good,side):
        members=getattr(self,'_hub_members',{}).get(self.markets[key].get('hub'),[key])
        stock=sum(self.markets[k]['stock'][good] for k in members);target=12*len(members)
        factor=max(.5,min(2.,1+(target-stock)/target*.25));mid=max(1,round(PRICES[good]*factor))
        return max(1,mid+(1 if side=='buy' else -1))
    def remaining(self,key,month):
        m=self.markets[key]
        return max(0,m['capacity']-(m['used'] if m['month']==month else 0))
    def available(self,key,good,month,reserve=True):return min(max(0,self.markets[key]['stock'][good]-(RESERVES.get(good,0) if reserve else 0)),self.remaining(key,month))
    def exchange(self,buyer_key,seller_key,good,quantity,price,treasury,accounts,month,at_war,reserve_seller=True):
        if buyer_key not in self.markets or seller_key not in self.markets or buyer_key==seller_key or good not in PRICES or type(quantity) is not int or not 1<=quantity<=100 or type(price) is not int or price<0:return False,'Invalid regional market order.'
        buyer,seller=self.markets[buyer_key],self.markets[seller_key];a,b=str(buyer['owner']),str(seller['owner'])
        if buyer['centre'] is None or seller['centre'] is None:return False,'Choose active market centres.'
        if a!=b and at_war(buyer['owner'],seller['owner']):return False,'Wartime trade is blocked.'
        if self.remaining(buyer_key,month)<quantity or self.available(seller_key,good,month,reserve=reserve_seller and a!=b)<quantity:return False,'Market stock, reserve or monthly throughput cannot fill this order.'
        cost=quantity*price
        if cost and treasury.get(a,0)<cost:return False,'Buyer has insufficient gold.'
        treasury[a]-=cost;treasury[b]=treasury.get(b,0)+cost
        seller['stock'][good]-=quantity;buyer['stock'][good]+=quantity
        for m in (buyer,seller):
            if m['month']!=month:m['month']=month;m['used']=0
            m['used']+=quantity
        self.project(accounts);return True,f'{quantity} {good} transferred between market centres for {cost} gold.'
    def craft(self,key,good,quantity,treasury,accounts,economy):
        if key not in self.markets or good not in RECIPES or type(quantity) is not int or not 1<=quantity<=100:return False,'Invalid workshop order.'
        m=self.markets[key]
        required=[b for b,r in NATION_RULES['production_buildings'].items() if r['good']==good]
        if not any(b in economy.get(p,{}).get('buildings',[]) for p in m['provinces'] for b in required):return False,f'Selected market requires a workshop producing {good}.'
        recipe=RECIPES[good];owner=str(m['owner']);cost=recipe['gold']*quantity
        if treasury.get(owner,0)<cost or any(m['stock'][g]<n*quantity for g,n in recipe['inputs'].items()):return False,'Selected market lacks workshop gold or local inputs.'
        treasury[owner]-=cost
        for g,n in recipe['inputs'].items():m['stock'][g]-=n*quantity
        m['stock'][good]+=quantity;self.project(accounts);return True,f'Created {quantity} {good} at {m["centre"]}.'
    def to_payload(self):return copy.deepcopy(dict(schema=2,markets=self.markets,next_id=self.next_id,preferred=self.preferred,listings=self.listings,next_listing_id=self.next_listing_id,production_carries=self.production_carries,hubs=self.hubs))
    @classmethod
    def from_payload(cls,payload,territories,country_count,accounts):
        system=cls()
        if payload is None:return system
        if not isinstance(payload,dict) or payload.get('schema') not in (1,2) or not isinstance(payload.get('markets'),dict):raise ValueError('Invalid regional markets')
        payload=copy.deepcopy(payload)
        hubs=payload.get('hubs',{})
        if not isinstance(hubs,dict) or any(not isinstance(k,str) or not isinstance(v,dict) or v.get('id')!=k or v.get('province') not in territories or not isinstance(v.get('name'),str) for k,v in hubs.items()):raise ValueError('Invalid historical market hubs')
        for m in payload['markets'].values():
            if isinstance(m,dict) and isinstance(m.get('stock'),dict):
                for g in PRICES:m['stock'].setdefault(g,0)
        seen=set()
        for key,m in payload['markets'].items():
            if not isinstance(m,dict) or m.get('id')!=key or type(m.get('owner')) is not int or not 0<=m['owner']<country_count:raise ValueError('Invalid market owner')
            if m.get('centre') is not None and m['centre'] not in territories:raise ValueError('Invalid market centre')
            if not isinstance(m.get('provinces'),list) or any(p not in territories or p in seen for p in m['provinces']):raise ValueError('Invalid market catchment')
            seen.update(m['provinces'])
            if m['centre'] is not None and m['centre'] not in m['provinces'] and not (m.get('hub') in payload.get('hubs',{}) and payload['hubs'][m['hub']].get('province')==m['centre']):raise ValueError('Market centre outside catchment')
            if not isinstance(m.get('stock'),dict) or set(m['stock'])!=set(PRICES) or any(type(n) is not int or n<0 for n in m['stock'].values()):raise ValueError('Invalid regional inventory')
            for field in ('capacity','used','month'):
                if type(m.get(field)) is not int or m[field]<(-1 if field=='month' else 0):raise ValueError('Invalid market capacity/clock')
        if type(payload.get('next_id')) is not int or payload['next_id']<1:raise ValueError('Invalid market identifier counter')
        preferred=payload.get('preferred',{})
        if not isinstance(preferred,dict) or any(k not in accounts or not isinstance(v,list) or any(p not in territories for p in v) for k,v in preferred.items()):raise ValueError('Invalid preferred centres')
        system.markets=copy.deepcopy(payload['markets']);system.next_id=payload['next_id'];system.preferred=copy.deepcopy(preferred)
        for owner,stock in accounts.items():
            for good in PRICES:
                if sum(m['stock'][good] for m in system.owned(int(owner)))!=stock.get(good,0):raise ValueError('Regional and national inventories disagree')
        listings=payload.get('listings',{});carries=payload.get('production_carries',{});counter=payload.get('next_listing_id',1)
        if not isinstance(listings,dict) or type(counter) is not int or counter<1 or not isinstance(carries,dict):raise ValueError('Invalid open market metadata')
        reserved={}
        for key,item in listings.items():
            if not isinstance(item,dict) or item.get('id')!=key or item.get('market') not in system.markets or type(item.get('owner')) is not int or item['owner']!=system.markets[item['market']]['owner'] or item.get('good') not in PRICES:raise ValueError('Invalid sell listing')
            if any(type(item.get(f)) is not int or item[f]<1 for f in ('quantity','price')) or type(item.get('turn')) is not int or item['turn']<0:raise ValueError('Invalid listing amount/price')
            pair=(item['market'],item['good']);reserved[pair]=reserved.get(pair,0)+item['quantity']
            if reserved[pair]>system.markets[item['market']]['stock'][item['good']]:raise ValueError('Unfunded sell listing')
        for owner,values in carries.items():
            if owner not in accounts or not isinstance(values,dict) or any(g not in PRICES or type(n) not in (int,float) or not math.isfinite(n) or not 0<=n<1 for g,n in values.items()):raise ValueError('Invalid fractional production carry')
        system.listings=copy.deepcopy(listings);system.production_carries=copy.deepcopy(carries);system.next_listing_id=counter
        system.hubs=copy.deepcopy(payload.get('hubs',{}));system._index_hubs()
        system.assignment={p:k for k,m in system.markets.items() for p in m['provinces']};return system


    def trim_listings(self):
        reserved={}
        for key,item in list(self.listings.items()):
            market=self.markets.get(item['market']);pair=(item['market'],item['good'])
            available=max(0,market['stock'][item['good']]-reserved.get(pair,0)) if market and market['owner']==item['owner'] and market['centre'] is not None else 0
            item['quantity']=min(item['quantity'],available)
            if not item['quantity']:self.listings.pop(key,None)
            else:reserved[pair]=reserved.get(pair,0)+item['quantity']
    def post_offer(self,market,good,quantity,price,owner,turn):
        self.trim_listings()
        return self._post_offer(market,good,quantity,price,owner,turn)
    def post_batch(self,orders):
        """Synchronous batch: no stock, topology or external edits between posts."""
        self.trim_listings();reserved={};results=[]
        for item in self.listings.values():
            pair=(item['market'],item['good']);reserved[pair]=reserved.get(pair,0)+item['quantity']
        for order in orders:
            result=self._post_offer(*order,reserved=reserved);results.append(result)
            if result[0]:
                pair=(order[0],order[1]);reserved[pair]=reserved.get(pair,0)+order[2]
        return results
    def _post_offer(self,market,good,quantity,price,owner,turn,reserved=None):
        m=self.markets.get(market)
        if not m or m['owner']!=owner or m['centre'] is None or good not in PRICES or type(quantity) is not int or not 1<=quantity<=10000 or type(price) is not int or not 1<=price<=10000:return False,'Choose your active market, a good, whole quantity and positive unit price.'
        amount=(sum(x['quantity'] for x in self.listings.values() if x['market']==market and x['good']==good)
                if reserved is None else reserved.get((market,good),0))
        if quantity>m['stock'][good]-amount:return False,'Not enough unlisted local stock.'
        key=f'offer-{self.next_listing_id:06d}'
        while key in self.listings:self.next_listing_id+=1;key=f'offer-{self.next_listing_id:06d}'
        self.next_listing_id+=1;self.listings[key]=dict(id=key,market=market,owner=owner,good=good,quantity=quantity,price=price,turn=int(turn))
        return True,key
    def cancel_offer(self,key,owner):
        if key not in self.listings or self.listings[key]['owner']!=owner:return False
        self.listings.pop(key);return True
    def neighbouring_markets(self,key,neighbors):
        market=self.markets.get(key)
        if not market:return set()
        same={k for k,m in self.markets.items() if market.get('hub') is not None and m.get('hub')==market['hub'] and m['owner']!=market['owner']}
        return same|{self.assignment[n] for p in market['provinces'] for n in neighbors.get(p,()) if n in self.assignment and self.assignment[n]!=key and self.markets[self.assignment[n]]['owner']!=market['owner']}
    def board(self,key,neighbors,at_war):
        self.trim_listings();near=self.neighbouring_markets(key,neighbors);owner=self.markets.get(key,{}).get('owner')
        return [copy.deepcopy(item) for item in self.listings.values() if item['market'] in near and not at_war(owner,item['owner'])]
    def purchase_offer(self,key,buyer,quantity,treasury,accounts,month,neighbors,at_war):
        self.trim_listings();item=self.listings.get(key)
        if not item or buyer not in self.markets or item['market'] not in self.neighbouring_markets(buyer,neighbors) or at_war(self.markets[buyer]['owner'],item['owner']) or type(quantity) is not int or not 1<=quantity<=min(100,item['quantity']):return False,'Offer is unavailable, not neighbouring, hostile or too small.'
        ok,message=self.exchange(buyer,item['market'],item['good'],quantity,item['price'],treasury,accounts,month,at_war,reserve_seller=False)
        if ok:
            item['quantity']-=quantity
            if not item['quantity']:self.listings.pop(key,None)
            self.trim_listings()
        return ok,message
