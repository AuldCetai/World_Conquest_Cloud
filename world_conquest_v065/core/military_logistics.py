"""Daily training, personnel-scaled upkeep and conserved food allowances."""
import json,math
from pathlib import Path
RULES=json.loads((Path(__file__).resolve().parents[1]/'data/content/military_logistics.json').read_text())
if type(RULES.get('unfortified_capture_days')) is not int or RULES['unfortified_capture_days']<1:raise ValueError('Invalid occupation duration')
UNITS=RULES['units']
if set(UNITS)!={'infantry','cavalry','artillery'}:raise ValueError('Invalid military unit catalog')
for unit,rule in UNITS.items():
    if type(rule.get('training_days')) is not int or rule['training_days']<1:raise ValueError('Invalid recruitment duration')
    if any(type(rule.get(k)) not in (int,float) or not math.isfinite(rule[k]) or rule[k]<0 for k in ('monthly_gold','daily_food')):raise ValueError('Invalid unit running cost')


def training_day(order,turn,duration):
    """An order queued today cannot train before the next day; one tick per day."""
    if turn<=order.get('queued_turn',turn-1) or turn<=order.get('last_training_turn',0):return False
    order['last_training_turn']=turn
    order['training_days']=min(duration,max(0,int(order.get('training_days',0)))+1)
    return order['training_days']>=duration


def daily_food(regiments):
    return sum(max(0,r['men'])/200*UNITS[r['unit']]['daily_food'] for r in regiments)


def monthly_maintenance(regiments):
    return math.ceil(sum(max(0,r['men'])/200*UNITS[r['unit']]['monthly_gold'] for r in regiments)-1e-9)


def consume_food(stock,demand,carry):
    raw=demand+carry;whole=int(raw+1e-9)
    available=max(0,stock.get('food',0));starving=available+1e-9<demand
    stock['food']=max(0,available-min(whole,available))
    return max(0,raw-whole),starving
