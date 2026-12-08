"""Physical province presence, distinct from stationary armies eligible for orders."""
def physical_armies(registry,orders,province=None):
    by_army={o.get('army_id'):o for o in orders};result={}
    for key,army in registry.records.items():
        if army.status not in ('stationed','visiting','moving'):continue
        order=by_army.get(key)
        location=(order.get('target') if order.get('status') in ('engaged','sieging') else order.get('source',army.province)) if order else army.province
        if location is None or (province is not None and location!=province):continue
        if any(r['men']>0 for r in army.regiments):result.setdefault(location,[]).append(key)
    return result
