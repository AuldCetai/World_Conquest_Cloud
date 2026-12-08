"""One explicit install boundary; the original economy functions stay intact."""
from copy import deepcopy
from .runtime import Runtime, CONFIG
from .construction import bound_construction


def install(e):
    runtime=Runtime(e);e['TRADE_TYPE_1']=runtime;e['TRADE_TYPE']='trade_type_1'
    e['Construction']=bound_construction(runtime);e['BUILDING_PROJECTS']=e['Construction']()
    e['BUILDING_COSTS']={b:r['cost'] for b,r in CONFIG['buildings'].items()}
    originals={}
    def replace(name,fn):
        originals[name]=e[name];e[name]=fn
    old_generate=e['generate_territory_economy']
    def generate():
        runtime.restore(dict(month=None,frozen={},paid=[],preferences={},food_day=None,food={},last_build={}))
        e['TRADE_ROUTES']=[];e['TRADE_ROUTE_ID']=1
        return old_generate()
    replace('generate_territory_economy',generate)
    old_ensure=e['ensure_economy_state']
    def ensure():
        money=dict(e['player_treasury']);reports=deepcopy(e['last_economy_report'])
        old_ensure();runtime.seed()
        # Legacy repair intentionally used integer accounts. Value economy keeps
        # fractional ducats and historical reports across presentation repairs.
        for key,value in money.items():
            if type(value) in (int,float):e['player_treasury'][key]=round(value,2)
        e['last_economy_report'].update(reports)
        for stock in e['player_resources'].values():
            for good in stock:
                if stock[good]:stock[good]=0
        for market in getattr(e.get('MARKET_ENGINE'),'markets',{}).values():
            for good in market['stock']:
                if market['stock'][good]:market['stock'][good]=0
    replace('ensure_economy_state',ensure)
    replace('territory_income',lambda p:round(runtime.local(p)['net'],2) if runtime.habitable(p) else 0)
    replace('territory_resource_yield',lambda p:('none',0))
    replace('_province_economy_record',lambda p:dict(income=e['territory_income'](p),resources={}))
    replace('player_economic_totals',lambda player,_snapshot=None:runtime.totals(player))
    replace('collect_player_income',runtime.collect)
    replace('collect_market_production',lambda *args:True)
    replace('_building_production',lambda *args:None)
    replace('refresh_ai_offers',lambda *args:None)
    replace('territory_supply_limit',runtime.supply)
    replace('army_food_source',runtime.food_source)
    old_relation=e['set_relation']
    def relation(*args,**kwargs):
        result=old_relation(*args,**kwargs);runtime.invalidate();return result
    replace('set_relation',relation)
    old_effect=e['_apply_event_effect'];old_description=e['_describe_effect']
    def monetary_effect(effect):
        if not isinstance(effect,dict):return effect
        value=deepcopy(effect);goods=value.pop('resources',{})
        value['treasury']=int(value.get('treasury',0))+sum(int(n)*e['GOODS_PRICES'].get(g,0) for g,n in goods.items())
        return value
    def apply_effect(owner,effect,label='event'):
        value=monetary_effect(effect)
        if not isinstance(value,dict):return []
        amount=value.pop('treasury',0);before=e['player_treasury'].get(str(owner),0)
        notes=old_effect(owner,value,label)
        if amount:
            e['player_treasury'][str(owner)]=round(max(0,before+amount),2);notes.append(f'Treasury {amount:+.2f} ducats')
        return notes
    replace('_apply_event_effect',apply_effect)
    replace('_describe_effect',lambda effect:old_description(monetary_effect(effect)))

    def construct(building):
        p=e.get('inspected_territory')
        if p not in e['TERRITORIES'] or building not in e['BUILDING_COSTS']:return
        ok,message=e['BUILDING_PROJECTS'].start(p,building,e['PLAYER'],e['turn_number'],e['territory_owner'],e['territory_controller'],e['territory_economy'],e['player_treasury'],e['BUILDING_COSTS'])
        e['log'](message)
        if ok:runtime.invalidate();e['update_ui']()
    replace('build_in_inspected_location',construct)
    def remove_level(building):
        p=e.get('inspected_territory')
        if p not in e['territory_economy'] or e['territory_owner'].get(p)!=e['PLAYER'] or e['territory_controller'].get(p)!=e['PLAYER']:return
        if e['BUILDING_PROJECTS'].pending(p,building):return e['log']('Finish or lose the current project before removing its building level.')
        rec=e['territory_economy'][p];levels=rec['trade_type_1']['levels']
        if not levels.get(building,0):return
        levels[building]-=1
        if not levels[building]:rec['buildings'][:]=[b for b in rec['buildings'] if b!=building]
        runtime.invalidate();e['log'](f'{building}: removed one level; workforce freed, no refund.');e['update_ui']()
    e['remove_economic_level']=remove_level
    old_queue=e['queue_recruitment']
    def queue(unit,quantity=1):
        try:n=int(quantity)
        except (ValueError,TypeError):return old_queue(unit,quantity)
        if n>0 and not runtime.can_recruit(e['PLAYER'],n*200,queued=True):
            e['log']('Recruitment needs more supported army capacity; build an Armory.');return
        return old_queue(unit,quantity)
    replace('queue_recruitment',queue)
    def ai_recruit(owner):
        if e['recruitment_queues'].get(str(owner)) or not runtime.can_recruit(owner):return
        owned=[p for p in e['owned_by'](owner) if e['territory_controller'].get(p)==owner]
        if not owned:return
        p=max(owned,key=lambda p:(-e['armies'].get(p,0),p))
        for unit in ('Artillery','Cavalry','Infantry'):
            rule=e['UNIT_RULES'][unit]
            if e['player_treasury'].get(str(owner),0)>=rule['gold']+CONFIG['equipment_gold'][unit] and e['player_manpower'].get(str(owner),0)>=rule['manpower']:
                e['recruitment_queues'].setdefault(str(owner),[]).append(dict(territory=p,unit=unit,remaining=1,queued_turn=e['turn_number']));return
    replace('ai_recruit_unit',ai_recruit)

    def replenish(owner,key):
        army=e['ARMY_REGISTRY'].records.get(key)
        if army and not runtime.can_recruit(owner,sum(200-r['men'] for r in army.regiments if r['men']>0)):return False
        ok,message=e['replenish'](e['_movement_state'](),key,owner,e['player_manpower'],e['player_treasury'],e['player_resources'],require_food=False)
        if owner==e['PLAYER']:e['log'](message)
        return ok
    replace('replenish_selected_army',lambda:replenish(e['PLAYER'],e['ARMY_SELECTION'].primary))
    def ai_month(owner):
        runtime.ai_build(owner);ai_recruit(owner)
        for key,army in e['ARMY_REGISTRY'].records.items():
            if army.owner==owner and army.status=='stationed':replenish(owner,key)
    replace('ai_market_turn',ai_month)

    old_steps=e['_advance_date_steps']
    def steps():
        yield from old_steps();runtime.invalidate()
        if e['is_month_start']():runtime.settle()
    replace('_advance_date_steps',steps)
    old_development=e['process_society_and_development']
    def development(owner):
        names=e['owned_by'](owner);before={p:dict(e['territory_economy'][p]['development']) for p in names}
        result=old_development(owner)
        for p in names:
            rec=e['territory_economy'][p];population=rec['trade_type_1']
            for kind,key in (('Agriculture','rural'),('Commerce','urban')):
                population[key]+=max(0,rec['development'][kind]-before[p][kind])*1000
            total=population['urban']+population['rural']
            if total:rec['demographics']['social_groups']={'Urban':100*population['urban']/total,'Rural':100*population['rural']/total}
        runtime.invalidate();return result
    replace('process_society_and_development',development)

    old_sidebar=e['update_location_sidebar']
    def sidebar():
        old_sidebar();p=e.get('inspected_territory')
        if p not in e['TERRITORIES'] or not e.get('province_explored',lambda p:True)(p):return
        v=e['territory_economy'][p]['trade_type_1'];r=runtime.local(p)
        rows=[f"Population: urban {v['urban']:,}; rural {v['rural']:,}",f"Jobs: urban {r['labor']['urban']:,}/{v['urban']:,}; rural {r['labor']['rural']:,}/{v['rural']:,}",
              f"Monthly output {r['gross']:.2f} - households {r['households']:.2f} - buildings {r['operating']:.2f} = {r['net']:.2f} ducats before trade."]
        if e.get('location_economy_label'):e['_write_text_widget'](e['location_economy_label'],rows)
        if e.get('location_recruitment_label'):
            text=e['location_recruitment_label'].get('1.0','end-1c')
            text=text.replace('Market food supply (regiment capacity)','Daily rural provision capacity (regiments)')
            e['_write_text_widget'](e['location_recruitment_label'],text.splitlines()+[f'Army support {e["military_men"](e["PLAYER"])} / {runtime.army_capacity(e["PLAYER"])} men'])
        for b,button in e.get('building_buttons',{}).items():
            if not e['BUILDING_PROJECTS'].pending(p,b):e['_sidebar_configure'](button,text=f"{e['BUILDING_ICONS'].get(b,'')} x{v['levels'].get(b,0)}")
        if e.get('economy_summary_label'):
            income,cost,net=runtime.totals(e['PLAYER']);e['_sidebar_configure'](e['economy_summary_label'],text=f'trade_type_1 | Monthly {income:.2f} - {cost:.2f} = {net:+.2f}\nArmy support {e["military_men"](e["PLAYER"])} / {runtime.army_capacity(e["PLAYER"])} men')
    replace('update_location_sidebar',sidebar)
    replace('update_economy_sidebar',lambda:None)  # level panel is refreshed with Location Details
    from .ui import build_controls
    replace('build_market_controls',lambda parent:build_controls(parent,runtime))
    e['_TRADE_TYPE_0_HOOKS']=originals
    return runtime


def building_tips():
    return {b:f"{b}: {r['cost']} ducats/level. {r['workers']} {r['workforce']} jobs.\nMonthly output {r['output']}; upkeep {r['upkeep']}.\nArmy support +{r['army_capacity']} men; export capacity +{r['export_capacity']}; craft levels +{r['craft_levels']}.\nLeft-click: construct level. Right-click: remove level, free workforce (no refund)." for b,r in CONFIG['buildings'].items()}
