"""Army selection and commands independent of Tk widgets."""
class ArmySelection:
    def __init__(self): self.ids=[]
    @property
    def primary(self): return self.ids[0] if self.ids else None
    def reconcile(self,registry,owner):
        result=[]
        for key in self.ids:
            resolved=registry.resolve_id(key)
            record=registry.records.get(resolved)
            if record and record.owner==owner and record.status in ('stationed','visiting','moving') and resolved not in result:
                result.append(resolved)
        self.ids=result
    def select(self,registry,key,owner,add=False):
        resolved=registry.resolve_id(key);record=registry.records.get(resolved)
        if record is None or record.owner!=owner or record.status not in ('stationed','visiting','moving'):return False
        if not add:self.ids=[resolved]
        elif resolved in self.ids:self.ids.remove(resolved)
        else:self.ids.append(resolved)
        return True
    def clear(self):self.ids=[]


class ArmySelectionLayer:
    def __init__(self):self.entries={}
    def reset(self):self.entries={}
    def refresh(self,canvas,ids,movement):
        desired={}
        for key in ids:
            items=canvas.find_withtag(f'stationed_army_{key}')
            if items:box=canvas.bbox(*items)
            else:
                entry=movement.entries.get(key)
                box=canvas.bbox(entry['ids']['marker']) if entry else None
            if box:desired[key]=(box[0]-2,box[1]-2,box[2]+2,box[3]+2)
        for key in set(self.entries)-set(desired):canvas.delete(self.entries.pop(key)[0])
        for key,box in desired.items():
            old=self.entries.get(key)
            if old is None:
                self.entries[key]=(canvas.create_rectangle(*box,fill='',outline='#ffe08a',width=2,
                    tags=('selected_army_highlight',f'army_selection_{key}')),box)
            elif old[1]!=box:
                canvas.coords(old[0],*box);self.entries[key]=(old[0],box)
        if desired:canvas.tag_raise('selected_army_highlight')


def recruit_army(state,province,unit_type,owner):
    from core.army_identity import UNITS
    from core.map_data import is_sea_zone
    if state.registry is None:raise ValueError('Army registry is required')
    if province not in state.territories or is_sea_zone(state.territories,province) or state.owners.get(province)!=owner or state.hosts.get(province)!=owner:
        raise ValueError('Recruitment requires an owned province')
    if unit_type not in UNITS:raise ValueError('Unknown unit type')
    state.registry.reconcile(state.territories,state.hosts,state.composition,state.orders,owner,armies=state.armies)
    candidates=[k for k in state.registry.stationed.get(province,()) if
                state.registry.records[k].owner==owner and state.registry.records[k].status=='stationed']
    if candidates:
        key=candidates[0];record=state.registry.records[key]
        record.regiments.extend(state.registry._new_regiments({unit_type:1}))
        record.composition[unit_type]+=1
    else:key=state.registry.create_army(owner,{unit_type:1},province)
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return key


def command_availability(state,ids,owner):
    from core.movement import friendly
    records=[state.registry.records.get(key) for key in ids] if state.registry else []
    if state.campaign and any(b['status']=='active' and set(ids)&set(b['participants']) for b in state.campaign.battles.values()):return False,False
    valid=bool(records) and len(set(ids))==len(ids) and all(record and record.owner==owner
        and record.status=='stationed' and state.hosts.get(record.province)==owner for record in records)
    if not valid:return False,False
    same=len({record.province for record in records})==1
    return len(records)>=2 and same,len(records)==1 and sum(records[0].composition.values())>=2


def merge_armies(state,ids,owner):
    ids=list(ids)
    if not command_availability(state,ids,owner)[0]:
        raise ValueError('Select at least two stationary friendly armies in the same controlled province')
    primary=state.registry.records[ids[0]]
    for key in ids[1:]:
        other=state.registry.records[key]
        for unit,count in other.composition.items():primary.composition[unit]+=count
        primary.regiments.extend(other.regiments);other.regiments=[]
        state.registry._retire(other,merged_into=primary.army_id)
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return primary.army_id


def split_army(state,key,picked,owner):
    from core.army_identity import UNITS,units
    if not command_availability(state,[key],owner)[1]:
        raise ValueError('Select one stationary friendly army with at least two regiments')
    source=state.registry.records[key]
    if (not isinstance(picked,dict) or set(picked)-set(UNITS)
            or any(type(value) is not int or value<0 for value in picked.values())):
        raise ValueError('Choose nonnegative whole unit counts')
    moved=units(picked);amount=sum(moved.values())
    if amount<1 or amount>=sum(source.composition.values()) or any(moved[u]>source.composition[u] for u in UNITS):
        raise ValueError('Both armies must remain nonempty and selected units must be available')
    regiments=state.registry.detach_regiments(source,moved)
    for unit in UNITS:source.composition[unit]-=moved[unit]
    child=state.registry.create_army(owner,moved,source.province,name=f'{source.name} detachment',parent_id=key)
    state.registry.records[child].regiments=regiments
    state.registry.records[child].formation=source.formation
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return child
