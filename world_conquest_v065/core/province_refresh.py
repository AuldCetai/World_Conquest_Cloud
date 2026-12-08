"""Conservative province refresh planning and commit-after-success semantics."""
from dataclasses import fields

LOCAL_FIELDS = frozenset(('owner', 'controller', 'fill_color', 'occupation_color',
    'owner_ring_color', 'marker_color', 'army_count', 'army_owner_color', 'label', 'movement', 'army_ids','army_metrics','army_anchor'))


def plan_updates(painted, current, dirty):
    if painted.keys() != current.keys():
        return None
    updates = {}
    for province in dirty:
        before, after = painted.get(province), current.get(province)
        if before is None or after is None:
            return None
        changed = {field.name for field in fields(after)
                   if getattr(before, field.name) != getattr(after, field.name)}
        if not changed <= LOCAL_FIELDS:
            return None
        if changed:
            updates[province] = (before, after, changed)
    return updates


def apply_and_acknowledge(dirty, painted, current, apply):
    """Failure leaves *all* dirty IDs and painted snapshots pending for repair."""
    pending = set(dirty)
    updates = plan_updates(painted, current, pending)
    if updates is None:
        return False
    apply(updates)
    for province in pending:
        painted[province] = current[province]
    dirty.difference_update(pending)
    return True
