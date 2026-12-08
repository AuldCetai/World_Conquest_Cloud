"""Exact market inputs, excluding the day and inventories. No speculative revisions."""
def mapping_key(values,sequence=False):
    revision=getattr(values,'mutation_revision',None)
    if revision is not None:return (id(values),revision)
    return tuple((k,tuple(v) if sequence else v) for k,v in values.items())

def layout_key(system,territories,neighbors,owners,controllers,accounts,capitals,impassable,transit):
    return (mapping_key(territories),mapping_key(neighbors,True),mapping_key(owners),mapping_key(controllers),
        tuple(accounts),tuple(capitals.items()) if system.centre_definitions is None else (),
        repr(system.centre_definitions),tuple(system.assignment_overrides.items()),
        tuple((k,tuple(v)) for k,v in system.preferred.items()),frozenset(impassable),frozenset(transit))

def capacity_key(territories,economy):
    from core.market_inputs import MarketInputs
    if isinstance(economy,MarketInputs):return (id(economy),economy.revision)
    return tuple((p,'Market' in economy.get(p,{}).get('buildings',()),
        int(economy.get(p,{}).get('development',{}).get('Infrastructure',0))) for p in territories)

def refresh(system,territories,neighbors,owners,controllers,economy,capitals,accounts,impassable=(),transit_only=(),capacity_epoch=None,prepare_only=False):
    layout=layout_key(system,territories,neighbors,owners,controllers,accounts,capitals,impassable,transit_only)
    capacity=capacity_key(territories,economy)
    previous=getattr(system,'_layout_key',None)
    capacity_changed=getattr(system,'_capacity_key',None)!=capacity
    capacity_due=capacity_changed and (capacity_epoch is None or capacity_epoch!=getattr(system,'_capacity_epoch',None))
    applied=False
    if system._key is None or previous!=layout or (system.centre_definitions is None and capacity_due):
        # Catchments must also notice in-place graph/coordinate edits, not just IDs.
        geography=(layout[0],layout[1],layout[6],layout[-2])
        if getattr(system,'_geography_key',None)!=geography:system._catchment_key=None
        yield from system.rebuild_steps(territories,neighbors,owners,controllers,economy,capitals,accounts,impassable,transit_only)
        system._geography_key=geography;applied=True
    elif capacity_due:
        for market in system.markets.values():
            infra=economy.get(market['centre'],{}).get('development',{}).get('Infrastructure',0)
            built=sum('Market' in economy.get(p,{}).get('buildings',()) for p in market['provinces'])
            market['capacity']=20+int(infra)*5+10*built
        applied=True
        if not prepare_only:system.sync(accounts)
    elif not prepare_only:system.sync(accounts)
    system._layout_key=layout;system._capacity_epoch=capacity_epoch;system._key=True
    if applied:system._capacity_key=capacity
