"""Announce each elimination once; revival permits a later new elimination."""
def newly_eliminated(candidates,live,announced):
    live=set(live);announced.difference_update(live)
    fresh=sorted(set(candidates)-live-announced)
    announced.update(fresh)
    return fresh

def restore_notices(value,candidates,live):
    valid=set(candidates)
    if value is None:return valid-set(live)
    if not isinstance(value,list) or any(type(p) is not int or p not in valid for p in value):
        raise ValueError('Invalid elimination notice state')
    return set(value)-set(live)
