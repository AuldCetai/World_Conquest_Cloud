"""Early-era 200-man regiments and deterministic personnel/stat helpers."""
import math,re

REGIMENT_SIZE=200
UNIT_PHASES={'artillery':'Shooting','cavalry':'Charge','infantry':'Melee'}
FORMATIONS={
    'line':dict(Shooting=1.,Charge=1.,Melee=1.,defense=1.),
    'column':dict(Shooting=.8,Charge=1.05,Melee=1.15,defense=.9),
    'skirmish':dict(Shooting=1.2,Charge=.85,Melee=.85,defense=1.1),
    'wedge':dict(Shooting=.8,Charge=1.25,Melee=.9,defense=.9),
}


def regiment_counts(regiments):
    counts=dict(infantry=0,cavalry=0,artillery=0)
    for regiment in regiments:
        if regiment['men']>0:counts[regiment['unit']]+=1
    return counts


def army_men(record):return sum(r['men'] for r in record.regiments)


def army_morale(record):
    men=army_men(record)
    return sum(r['men']*r['morale'] for r in record.regiments)/men if men else 0.


def format_men(men):
    """6400 -> 6,4k; retain up to individual-men precision below 1000."""
    return f'{max(0,int(men))/1000:.3f}'.rstrip('0').rstrip('.').replace('.',',')+'k'


def movement_fatigue(record,terrain_cost=1.):
    factor=max(0.,1.-.1*max(.25,float(terrain_cost)))
    for regiment in record.regiments:
        if regiment['men']>0:regiment['morale']=round(regiment['morale']*factor,8)


def validate_regiments(regiments,seen):
    if not isinstance(regiments,list):raise ValueError('Invalid regiment collection')
    for r in regiments:
        if not isinstance(r,dict):raise ValueError('Invalid regiment')
        key=r.get('regiment_id')
        if not isinstance(key,str) or not re.fullmatch(r'reg-[0-9]{8,}',key) or key in seen:raise ValueError('Duplicate/invalid regiment ID')
        seen.add(key)
        if r.get('unit') not in UNIT_PHASES or type(r.get('men')) is not int or not 0<=r['men']<=REGIMENT_SIZE:
            raise ValueError('Invalid regiment type/strength')
        for field in ('morale','fortitude'):
            value=r.get(field)
            if type(value) not in (int,float) or not math.isfinite(value):raise ValueError('Invalid regiment statistic')
        if not 0<=r['morale']<=1 or not 0<r['fortitude']<=10:raise ValueError('Invalid morale/fortitude')
