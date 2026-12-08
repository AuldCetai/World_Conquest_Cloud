"""Live national capitals, independent of historical scenario definitions."""


def resolve_capital(capitals, tag, historical, owned, economy):
    """Keep an owned capital; otherwise use most development, then province ID.

    Empty entries deliberately remember elimination: revival must select a live
    province rather than silently restoring an obsolete historical seat.
    """
    current = capitals.get(tag, historical)
    if current in owned:
        capitals[tag] = current
        return current

    def ranking(province):
        development = economy.get(province, {}).get('development', {})
        return (-sum(development.values()), province)

    capitals[tag] = min(owned, key=ranking) if owned else ''
    return capitals[tag]
