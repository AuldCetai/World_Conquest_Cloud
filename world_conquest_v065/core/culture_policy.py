"""Development-weighted identity, acceptance and shared estate privileges."""
import math

LEVELS=('Hostile','Discriminated','Neutral','Accepted','Integrated','Primary')
UNREST={'Hostile':20.,'Discriminated':10.,'Neutral':0.,'Accepted':-3.,'Integrated':-6.,'Primary':-10.}
ABSENCE_LABELS={'Uninhabited','Uninhabited Arctic','No established religion'}

def development_shares(owner,owners,economy,group='cultures'):
    totals={};development=0.
    for province,holder in owners.items():
        record=economy.get(province,{})
        if holder!=owner or record.get('resource')=='none':continue
        weight=sum(max(0,float(v)) for v in record.get('development',{}).values())
        if not weight:continue
        parts=record.get('demographics',{}).get(group,{})
        total=sum(max(0,float(v)) for v in parts.values())
        if not total:continue
        for culture,percent in parts.items():
            if culture in ABSENCE_LABELS:continue
            totals[culture]=totals.get(culture,0.)+weight*max(0,float(percent))/total
    development=sum(totals.values())
    return {culture:dict(development=value,percentage=value/development*100) for culture,value in sorted(totals.items(),key=lambda item:(-item[1],item[0]))}

def identity(system,owner,primary):
    key=str(owner)
    system.culture_primary.setdefault(key,primary)
    system.culture_acceptance.setdefault(key,{})
    return system.culture_primary[key]

def status(system,owner,culture):
    key=str(owner)
    if system.culture_primary.get(key)==culture:return 'Primary'
    return system.culture_acceptance.get(key,{}).get(culture,'Neutral')

def change(system,owner,culture,direction,day,present,cooldown):
    key=str(owner)
    if culture not in present or direction not in (-1,1):return False,'Choose a culture present in your country.'
    remaining=system.culture_changes.get(key,-cooldown)+cooldown-day
    if remaining>0:return False,f'Culture status can change again in {remaining} days.'
    old=status(system,owner,culture);level=LEVELS.index(old)
    if old=='Primary':return False,'Promote another Integrated culture to change your sole Primary culture.'
    if not 0<=level+direction<len(LEVELS):return False,'This culture is already at the lowest status.'
    new=LEVELS[level+direction]
    if new=='Primary':
        previous=system.culture_primary.get(key)
        if previous:system.culture_acceptance.setdefault(key,{})[previous]='Integrated'
        system.culture_primary[key]=culture
        system.culture_acceptance.setdefault(key,{}).pop(culture,None)
    else:system.culture_acceptance.setdefault(key,{})[culture]=new
    system.culture_changes[key]=day
    return True,f'{culture}: {old} -> {new}.'

def cultural_unrest(system,owner,parts):
    total=sum(max(0,float(value)) for value in parts.values())
    return sum(UNREST[status(system,owner,c)]*max(0,float(v))/total for c,v in parts.items()) if total else 0.

def active_foreign(system,owner,estate):
    return str(owner) not in system.nomadic and status(system,owner,estate['culture']) in ('Accepted','Integrated')

def accept_estate(system,owner,culture,kind,shares,rules):
    key=str(owner)
    if str(owner) in system.nomadic:return False,'Nomadic nations use Clansmen instead of foreign estates.'
    if culture not in shares or kind not in rules['estates'] or kind in ('crown','clansmen'):return False,'Choose a present foreign culture and a social estate.'
    if status(system,owner,culture) not in ('Accepted','Integrated'):return False,'Foreign estates require Accepted or Integrated status.'
    estates=system.foreign_estates.setdefault(key,{})
    identifier=f'{culture} {kind.title()}'
    if identifier in estates:return False,'This foreign estate already exists.'
    native=system.estates[key][kind];grant=native['power']*min(1.,shares[culture]['percentage']/100)
    native['power']-=grant
    estates[identifier]=dict(culture=culture,type=kind,power=grant,loyalty=native['loyalty'],privileges=[])
    return True,f'Accepted estate: {identifier}.'

def effective_loyalty(estate,kind,rules):
    catalog=rules.get('estate_privileges',{}).get(kind,{})
    bonus=sum(catalog[p].get('loyalty',0) for p in estate.get('privileges',[]) if p in catalog)
    return max(0,min(100,estate['loyalty']+bonus))

def disloyalty(system,owner,rules):
    key=str(owner)
    from core.estate_goods import active_kinds
    entries=[(kind,e) for kind,e in system.estates.get(key,rules['estates']).items() if kind!='crown' and kind in active_kinds(system,owner,rules)]
    entries +=[(e['type'],e) for e in system.foreign_estates.get(key,{}).values() if active_foreign(system,owner,e)]
    return sum(max(0,40-effective_loyalty(e,kind,rules))*e['power']/100 for kind,e in entries)

def toggle_privilege(system,owner,estate_name,privilege,rules):
    key=str(owner);foreign=system.foreign_estates.get(key,{}).get(estate_name)
    estate=foreign or system.estates.get(key,{}).get(estate_name)
    kind=foreign['type'] if foreign else estate_name
    from core.estate_goods import active_kinds
    if not foreign and kind not in active_kinds(system,owner,rules):return False,'This estate is suspended.'
    if estate is None or privilege not in rules.get('estate_privileges',{}).get(kind,{}):return False,'Unknown estate privilege.'
    selected=estate.setdefault('privileges',[])
    if privilege in selected:selected.remove(privilege);return True,'Privilege revoked.'
    if foreign and not active_foreign(system,owner,foreign):return False,'Restore foreign culture acceptance before granting privileges.'
    selected.append(privilege);return True,'Privilege granted.'

def validate(system,players,rules):
    valid={str(i) for i in range(players)}
    if any(set(value)-valid for value in (system.culture_primary,system.culture_acceptance,system.culture_changes,system.foreign_estates)):raise ValueError('Invalid culture nation')
    for key,primary in system.culture_primary.items():
        if not isinstance(primary,str) or not primary:raise ValueError('Invalid primary culture')
    for key,values in system.culture_acceptance.items():
        if not isinstance(values,dict) or any(not isinstance(c,str) or not c or s not in LEVELS[:-1] for c,s in values.items()):raise ValueError('Invalid culture status')
    if any(type(day) is not int or day<1 for day in system.culture_changes.values()):raise ValueError('Invalid acceptance clock')
    for key,estates in system.foreign_estates.items():
        if not isinstance(estates,dict):raise ValueError('Invalid foreign estates')
        for name,e in estates.items():
            if (not isinstance(e,dict) or not isinstance(e.get('culture'),str) or not e['culture'] or
                e.get('type') not in rules['estates'] or e['type'] in ('crown','clansmen') or name!=f"{e.get('culture')} {e['type'].title()}" or
                any(type(e.get(k)) not in (int,float) or not math.isfinite(e[k]) or not 0<=e[k]<=100 for k in ('power','loyalty'))):raise ValueError('Invalid foreign estate')
    for key in valid:
        for name,e in [*system.estates[key].items(),*system.foreign_estates.get(key,{}).items()]:
            kind=e.get('type',name);privileges=e.get('privileges',[])
            if (not isinstance(privileges,list) or len(set(privileges))!=len(privileges) or
                    set(privileges)-rules.get('estate_privileges',{}).get(kind,{}).keys()):raise ValueError('Invalid estate privileges')
