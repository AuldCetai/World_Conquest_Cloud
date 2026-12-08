"""Undoable Area/Market commands for the source-protected editor document."""
import json

def area_id(document,province):
    return next((k for k,a in document.catalogs['areas.json']['maps'][document.map_id]['areas'].items() if province in a['provinces']),None)

def definitions(document):return document.catalogs['historical_markets.json']['maps'][document.map_id]

def membership(document,province):
    from core.editor_map_modes import starting_markets
    key=(id(document.rows),tuple(document.rows),repr(definitions(document)),repr(document.catalogs['historical_markets.json'].get('assignments',{})))
    if getattr(document,'_membership_preview_key',None)!=key:
        document._membership_preview=starting_markets(document);document._membership_preview_key=key
    system=document._membership_preview
    # Membership is geographic; occupation can suspend national participation
    # without removing the province from the configured Market.
    overrides=document.catalogs['historical_markets.json'].get('assignments',{}).get(document.map_id,{})
    return overrides.get(province,getattr(system,'_catchment_assignment',{}).get(province))

def set_memberships(document,provinces,target_area,market='automatic',centre=False):
    provinces=set(provinces)
    if not provinces or not provinces<=document.rows.keys():raise ValueError('Choose existing land provinces')
    if any(document.rows[p][1] in ('Sea Zone','Ocean') for p in provinces):raise ValueError('Areas and markets apply to land')
    state=document.snapshot()
    try:
        areas=document.catalogs['areas.json']['maps'][document.map_id]['areas']
        if target_area not in areas:raise ValueError('Choose an existing Area')
        regions=document.catalogs['regions.json']['maps'][document.map_id]['regions']
        region={p:k for k,r in regions.items() for p in r['provinces']}
        if any(region[p]!=areas[target_area]['region'] for p in provinces):raise ValueError('An Area must stay within one Region')
        affected={area_id(document,p) for p in provinces}|{target_area}
        for key in affected:
            areas[key]['provinces']=sorted(set(areas[key]['provinces'])-provinces if key!=target_area else set(areas[key]['provinces'])|provinces)
        from core.editor_boundaries import cached_segments
        graph={p:set(filter(None,r[5].split(';'))) for p,r in document.rows.items()}
        for members in (cached_segments(document) or {}).values():
            for p in members:graph[p].update(set(members)-{p})
        for r in document.rows.values():
            if r[1]=='Sea Zone':
                ns={p for p in r[5].split(';') if p in graph and document.rows[p][1] not in ('Sea Zone','Ocean')}
                for p in ns:graph[p].update(ns-{p})
        for key in affected:
            a=areas[key];members=set(a['provinces'])
            if not members:del areas[key];continue
            if len(members)>5:raise ValueError('Areas can contain at most 5 provinces; move a smaller selection')
            seen={min(members)};todo=list(seen);links=[]
            while todo:
                p=todo.pop()
                for q in sorted(graph[p]&members-seen):seen.add(q);todo.append(q);links.append([p,q])
            if seen!=members:raise ValueError('Area members must remain geographically adjacent')
            a['links']=links
            if len(members)<3:a['exception']='Editor assignment: temporarily below 3 provinces'
            else:a.pop('exception',None)
        catalog=document.catalogs['historical_markets.json'];hubs={h['id']:h for h in definitions(document)}
        if market not in ('automatic','unassigned') and market not in hubs:raise ValueError('Unknown Market')
        if market in hubs and any(any(json.loads(document.full_row(p)[12]).get(k) for k in ('impassable','uninhabited')) for p in provinces):raise ValueError('Market members need habitable land')
        if market!='automatic' and any(h['province'] in provinces and h['id']!=market for h in hubs.values()):
            raise ValueError('Move the existing Market centre before assigning its province to another Market')
        overrides=catalog.setdefault('assignments',{}).setdefault(document.map_id,{})
        for p in provinces:
            if market=='automatic':overrides.pop(p,None)
            else:overrides[p]=None if market=='unassigned' else market
        if centre:
            if len(provinces)!=1:raise ValueError('A market centre must be one inspected province')
            p=next(iter(provinces));hub=membership(document,p) if market=='automatic' else market
            if hub not in hubs:raise ValueError('Choose a Market before setting its centre')
            if json.loads(document.full_row(p)[12]).get('impassable') or json.loads(document.full_row(p)[12]).get('uninhabited'):raise ValueError('A centre needs habitable land')
            if any(h['province']==p and k!=hub for k,h in hubs.items()):raise ValueError('This province is already another Market centre')
            hubs[hub].update(province=p,placement='manually moved in editor');hubs[hub].pop('offset_map_units',None);overrides[p]=hub
        elif len(provinces)==1 and any(h['province'] in provinces for h in hubs.values()):
            raise ValueError('Each Market keeps one centre. Select a different province and check Market centre to move it')
        document._membership_preview_key=None
    except Exception:document.restore(state);document._membership_preview_key=None;raise


def validate_market_catalog(document):
    hubs=definitions(document);ids={h['id'] for h in hubs}
    if len(ids)!=len(hubs) or len({h['province'] for h in hubs})!=len(hubs):raise ValueError('Each Market needs one distinct centre')
    for h in hubs:
        p=h['province']
        if p not in document.rows or document.rows[p][1] in ('Sea Zone','Ocean') or any(json.loads(document.full_row(p)[12]).get(k) for k in ('impassable','uninhabited')):raise ValueError('Move the invalid Market centre: '+h['name'])
    overrides=document.catalogs['historical_markets.json'].get('assignments',{}).get(document.map_id,{})
    if any(h['province'] in overrides and overrides[h['province']]!=h['id'] for h in hubs):raise ValueError('A Market centre must belong to its own Market')
    for p,hub in overrides.items():
        if p not in document.rows or document.rows[p][1] in ('Sea Zone','Ocean') or (hub is not None and (hub not in ids or any(json.loads(document.full_row(p)[12]).get(k) for k in ('impassable','uninhabited')))):raise ValueError('Invalid Market membership override: '+p)
