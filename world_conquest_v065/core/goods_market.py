"""Finite bilateral commodity transfers and manufactured goods."""
import json
from pathlib import Path
_catalog=json.loads((Path(__file__).resolve().parents[1]/'data/content/trade_goods.json').read_text(encoding='utf-8'))
PRICES=_catalog['prices'];NATURAL_GOODS=tuple(_catalog['natural_goods']);RECIPES=_catalog['recipes']
if set(NATURAL_GOODS)&set(RECIPES) or set(NATURAL_GOODS)|set(RECIPES)!=set(PRICES) or any(set(r['inputs'])-set(PRICES) for r in RECIPES.values()):raise ValueError('Invalid goods catalog')
RESERVES={'food':4,'iron':2,'wood':2}

def transfer(buyer,seller,good,quantity,price,treasury,stocks):
    if buyer==seller or good not in PRICES or type(quantity) is not int or not 1<=quantity<=100 or type(price) is not int or price<1:
        return False,'Invalid market order.'
    a,b=str(buyer),str(seller);cost=quantity*price
    if a not in treasury or b not in treasury or a not in stocks or b not in stocks:return False,'Unknown market participant.'
    if treasury[a]<cost:return False,'Buyer has insufficient gold.'
    if stocks[b].get(good,0)<quantity:return False,'Seller has insufficient stock.'
    treasury[a]-=cost;treasury[b]+=cost
    stocks[b][good]-=quantity;stocks[a][good]=stocks[a].get(good,0)+quantity
    return True,f'{quantity} {good} exchanged for {cost} gold.'

def manufacture(owner,good,quantity,treasury,stocks):
    if good not in RECIPES or type(quantity) is not int or not 1<=quantity<=100:return False,'Invalid manufacturing order.'
    key=str(owner);recipe=RECIPES[good];stock=stocks.get(key,{})
    if treasury.get(key,0)<recipe['gold']*quantity:return False,'Insufficient manufacturing gold.'
    if any(stock.get(k,0)<n*quantity for k,n in recipe['inputs'].items()):return False,'Insufficient recipe inputs.'
    treasury[key]-=recipe['gold']*quantity
    for k,n in recipe['inputs'].items():stock[k]-=n*quantity
    stock[good]=stock.get(good,0)+quantity
    return True,f'Created {quantity} {good}.'


def raw_yields(primary,amount):
    """Every land province produces background raw goods; its primary dominates."""
    return {g:float(amount) if g==primary else _catalog.get('background_yield',{}).get(g,.1) for g in NATURAL_GOODS} if primary in NATURAL_GOODS else {}
