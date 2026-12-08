"""Stable explored province-border source; ownership borders remain separate."""
def explored_source(package,known,enabled,territories,size):
    from core.geometry_display import GeometryBorderSource
    base=package['precise_borders']
    revision=(base,frozenset(known),bool(enabled),tuple(size))
    old=package.get('explored_border_source')
    if old is not None and old[0]==revision:return old[1]
    source=base.filtered(known) if enabled else GeometryBorderSource({},territories,size)
    package['explored_border_source']=(revision,source)
    return source
