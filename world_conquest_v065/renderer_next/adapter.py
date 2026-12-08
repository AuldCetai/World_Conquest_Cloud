"""Read-only game adapter. Imports no Tk, numpy, GL or game startup module."""
from .contracts import Appearance,Overlay,Snapshot
from core.goods_visuals import COLORS as GOOD_COLORS

def rgba(value,alpha=1.):
    if value is None:return (0.,0.,0.,0.)
    value=value.lstrip('#')
    if len(value)!=6:raise ValueError('Expected hex RGB')
    return (*(int(value[i:i+2],16)/255 for i in (0,2,4)),alpha)

def army_background(friendly,hostile):
    if friendly:return (.82,.95,.82,1.)
    if hostile:return (1.,.82,.82,1.)
    return (1.,1.,1.,1.)


def game_snapshot(g,geometry_revision,revision):
    """Call on the game's Tk thread after ensure_military_state/intelligence.

    Political knowledge and routes are taken from the game's existing observers;
    hidden current ownership and hostile future orders never enter this snapshot.
    No state reconciliation, clock advancement or mutation occurs here.
    """
    from core.intelligence import related
    from core.army_presence import physical_armies
    from core.tactical_visuals import tactical_contacts
    territories=g['TERRITORIES'];intel=g['INTELLIGENCE'];player=g['PLAYER']
    known=intel.known if intel.initialized else set(territories)
    visible=intel.visible if intel.initialized else set(territories)
    visibility={p:2 if p in visible else 1 if p in known else 0 for p in territories}
    option=lambda name:g.get('_map_option',lambda name,default:default)(name,True)
    mode=g['map_mode_var'].get() if g.get('map_mode_var') is not None else 'Political'
    neutral=next((i for i,n in enumerate(g.get('PLAYER_NAMES',())) if n=='Neutral'),None)
    owner_tag=lambda owner:'Neutral' if neutral is not None and owner==neutral else g.get('COUNTRY_BY_INDEX',{}).get(owner,{}).get('tag',str(owner))
    appearances={};overlays=[]
    def add(key,kind,p,**values):
        if p in visible:overlays.append(Overlay(key,kind,p,tuple(territories[p][:2]),**values))
    for p,territory in territories.items():
        if p not in known:
            appearances[p]=Appearance('Unknown','Unknown',(0.,0.,0.,0.),(0.,0.,0.,0.));continue
        owner=g['map_observed_owner'](p);controller=g['map_observed_controller'](p,owner)
        if mode in ('Political','Ownership (polygons)','Markets','Regions'):
            fill,occupation=g['_province_raster_colors'](p,mode)
        else:
            fill=g['territory_map_color'](p,mode);occupation=None
        appearances[p]=Appearance(owner_tag(owner),owner_tag(controller),rgba(fill,.62),rgba(occupation,.62) if occupation else rgba(fill,.62))
        if p in visible and territory[2] not in ('Sea Zone','Ocean') and (mode!='Primary Culture' or g['territory_owner'].get(p)==player):
            good=g['province_trade_good'](p) if mode=='Trade goods' else None
            if good in GOOD_COLORS:
                add('good:'+p,'good',p,asset=good,layer=12)
            else:add('location:'+p,'location',p,color=rgba(g['_owner_marker_color'](p)),layer=10)
            if option('map_labels_var') and mode not in ('Provinces','Areas'):
                add('label:'+p,'label',p,text=g['location_display_name'](p),offset=(0.,10.),color=(.82,.88,.9,1.),layer=11)
    if option('map_capitals_var'):
        for tag,country,p in g['capital_locations_on_map']():
            if mode=='Primary Culture' and g['territory_owner'].get(p)!=player:continue
            add('capital:'+tag,'capital',p,color=(1.,.83,.3,1.),layer=20)
    if mode=='Connections':
        for p in sorted(known):
            for q in g.get('NEIGHBORS',{}).get(p,()):
                if q in known and p<q:
                    overlays.append(Overlay('connection:'+p+':'+q,'connection',p,tuple(territories[p][:2]),
                                            end=tuple(territories[q][:2]),color=(.4,.6,.7,1.),layer=-10))
    registry=g['ARMY_REGISTRY'];orders=g['pending_movement_orders']
    shown={o['army_id']:o for o in g['_visible_movement_orders']()}
    selected=set(g['ARMY_SELECTION'].ids)
    inspected_army=g.get('INSPECTED_ARMY_ID')
    if inspected_army:selected.add(inspected_army)
    friendly=lambda owner:related(owner,player,g['is_allied'],g['SUBJECTS'])
    def army_color(owner):return (0.22,.85,.38,1.) if friendly(owner) else (.95,.18,.16,1.) if g['at_war'](player,owner) else (.63,.65,.68,1.)
    if option('map_armies_var'):
        for province,ids in physical_armies(registry,orders).items():
            ids=[key for key in ids if g['army_is_visible'](key)]
            for index,key in enumerate(ids):
                record=registry.records[key];order=shown.get(key);point=tuple(territories[province][:2])
                offset=(0.,(index-(len(ids)-1)/2)*10.8)
                color=army_color(record.owner)
                men=sum(r['men'] for r in record.regiments)
                if order and order.get('status') not in ('engaged','sieging','blocked') and not order.get('hide_route'):
                    source=order['source'];target=order['target'];a=territories[source][:2];b=territories[target][:2]
                    # Physical presence is the source until the arrival resolver commits.
                    route=[source,target,*order.get('waypoints',())]
                    route=list(dict.fromkeys(route))
                    path=[]
                    for p in route:
                        if p not in known:break
                        path.append(tuple(territories[p][:2]))
                    if len(path)>1:overlays.append(Overlay(f'route:{key}','route',province,path[0],end=path[-1],points=tuple(path),asset='' if len(path)==len(route) else 'continuation',color=color,layer=25))
                # Moving armies use a relationship frame around the national flag.
                if province in visible or friendly(record.owner):
                    from core.regiments import army_morale
                    detailed=friendly(record.owner);morale=army_morale(record) if detailed else .5
                    plaque_color=(220*(1-morale)/255,(80+160*morale)/255,64/255,1.)
                    text=f'{men/1000:.1f}k'.replace('.',',') if detailed else '??'
                    overlays.append(Overlay('army:'+key,'army',province,point,color=plaque_color,background=army_background(friendly(record.owner),g['at_war'](player,record.owner)),asset=owner_tag(record.owner),offset=offset,army_ids=(key,),text=text,layer=40,moving=bool(order)))
                    if key in selected:overlays.append(Overlay('selected:'+key,'selection',province,point,color=army_color(record.owner),offset=offset,text=text,asset='stationary',layer=42,moving=bool(order)))
    battles,predicted=tactical_contacts(registry,orders,g['at_war'],g['army_is_visible'])
    for kind,provinces in (('battle',battles),('contact',predicted)):
        for p in provinces:add(kind+':'+p,kind,p,color=(1.,.26,.15,1.),offset=(20.,0.),layer=50)
    engine=g.get('COMBAT_ENGINE')
    if engine:
        for p,siege in engine.sieges.items():
            if siege.get('status') in ('active','insufficient_manpower'):add('siege:'+p,'siege',p,color=(1.,.7,.2,1.),offset=(20.,18.),layer=51)
    for p,values in g['territory_economy'].items():
        if 'Fort' in values.get('buildings',()):add('fort:'+p,'fort',p,color=(.88,.82,.65,1.),offset=(-14.,0.),layer=30)
    market=g.get('MARKET_ENGINE')
    if mode=='Markets' and market:
        seen_centres=set()
        for market_id,entry in market.markets.items():
            if entry['centre'] in seen_centres:continue
            seen_centres.add(entry['centre'])
            if entry.get('hub') is not None or entry['owner']<=g.get('ACTIVE_AI_COUNT',10**6):add('market:'+str(market_id),'label',entry['centre'],text='M',color=(1.,.86,.2,1.),layer=35)
    geographic_labels={}
    if mode=='Provinces':
        geographic_labels={'province:'+p:(g['location_display_name'](p),(p,)) for p in known}
    elif mode=='Areas' and g.get('AREA_CATALOG'):
        geographic_labels={'area:'+key:(a['name'],tuple(p for p in a['provinces'] if p in known)) for key,a in g['AREA_CATALOG'].areas.items() if any(p in known for p in a['provinces'])}
    inspected=g.get('inspected_territory')
    return Snapshot(geometry_revision,revision,appearances,visibility,tuple(overlays),{'graphics_profile':g['graphics_profile_var'].get() if g.get('graphics_profile_var') is not None else 'Office','visual_relief':mode in ('Political','Connections','Ownership (polygons)','Provinces'), 'borders':option('map_borders_var'),'country_labels':option('map_country_labels_var') and mode in ('Political','Connections','Ownership (polygons)')},
                    g.get('get_key_bindings',lambda:{})(),inspected if inspected in known else None,
                    {c['tag']:c.get('short_name') or c['tag'] for c in g.get('COUNTRY_BY_INDEX',{}).values()},
                    {'Small':.75,'Standard':1.,'Large':1.25}.get(g['map_country_label_size_var'].get(),1.) if g.get('map_country_label_size_var') is not None else 1.,geographic_labels)
