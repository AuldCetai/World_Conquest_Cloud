"""Monthly estate availability. Stock is checked, never silently consumed."""
import math

def active_kinds(system,owner,rules):
    return ('clansmen',) if str(owner) in system.nomadic else tuple(k for k in rules['estates'] if k!='clansmen')

def shortage(kind,stocks,development,rules):
    rule=rules.get('estate_goods',{}).get(kind)
    if not rule:return dict(missing=[],required=0,penalty=0.)
    required=max(1,math.ceil(development*rules.get('estate_goods_per_development',.02)))
    missing=[g for g in rule['goods'] if stocks.get(g,0)<required]
    return dict(missing=missing,required=required,penalty=round(rules.get('estate_shortage_monthly_penalty',3)*len(missing)/len(rule['goods']),3))

def reserves(system,owner,development,rules):
    """AI keeps an availability reserve for the currently enabled social estates."""
    demand={}
    for kind in active_kinds(system,owner,rules):
        state=shortage(kind,{},development,rules)
        for good in state['missing']:demand[good]=state['required']
    return demand
