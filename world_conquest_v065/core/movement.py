"""Deterministic movement rules over explicit state; no UI, clock, RNG or I/O.

The caller normalizes legacy military state first. Mutable containers are shared
with the caller; existing pending-order dictionaries remain the save contract.
"""
from dataclasses import dataclass
from typing import Mapping, MutableMapping, Callable
from core.army_identity import ArmyRegistry
from core.regiments import movement_fatigue
from core.map_data import is_sea_zone


COMPOSITION_ERROR = 'Army composition is inconsistent; repair it and retry.'
SELECTION_PRIORITY = ('artillery', 'cavalry', 'infantry')


@dataclass(slots=True)
class MovementState:
    territories: Mapping
    neighbors: Mapping
    owners: Mapping
    armies: MutableMapping
    composition: MutableMapping
    orders: list
    registry: ArmyRegistry | None = None
    controllers: MutableMapping | None = None
    at_war: Callable | None = None
    military_access: Callable | None = None
    battle: Callable | None = None
    neutral_owner: int | None = None
    terrain: Callable | None = None
    environment: Callable | None = None
    campaign: object | None = None
    fortified: Callable | None = None
    roll: Callable | None = None
    leader_for: Callable | None = None
    impassable: frozenset = frozenset()

    @property
    def hosts(self):return self.controllers if self.controllers is not None else self.owners


@dataclass(frozen=True, slots=True)
class Arrival:
    """Transient notification for UI logging; never serialized into the save."""
    destination: str
    owner: int
    amount: int
    travel_days: int
    army_id: str | None = None
    surviving_army_id: str | None = None
    captured_from: int | None = None


def travel_days_for(composition, unit_days):
    """An army takes as long as its slowest non-empty unit type."""
    return max((days for unit, days in unit_days.items() if composition.get(unit, 0) > 0), default=10)


def edge_travel_days(state,source,target,composition,unit_days,army_id=None):
    base=travel_days_for(composition,unit_days)
    from core.location_environment import edge_days
    duration=base if state.environment is None else edge_days(base,state.environment(source),state.environment(target))
    maneuver=state.leader_for(army_id).get("maneuver",0) if state.leader_for and army_id else 0
    return max(1,round(duration*(1-.04*maneuver)))


def route_remaining_days(state,order,turn,unit_days):
    record=state.registry.records.get(order.get('army_id')) if state.registry else None
    composition=record.composition if record else order['composition']
    path=[order['target']]+order.get('waypoints',[])
    return max(0,order['arrival_turn']-turn)+sum(edge_travel_days(state,a,b,composition,unit_days,record.army_id if record else None) for a,b in zip(path,path[1:]))


def friendly(state, province, owner):
    return (province not in state.impassable and not is_sea_zone(state.territories,province) and state.owners.get(province) == owner
            and (state.controllers is None or state.controllers.get(province, owner) == owner))


def entry_permission(state,province,owner):
    if province not in state.territories or province in state.impassable:return False
    if is_sea_zone(state.territories,province):return False
    if state.neutral_owner is not None and state.owners.get(province)==state.neutral_owner:return True  # TODO: exploration and colonisation
    for ruler in {state.owners.get(province),state.hosts.get(province)}:
        if ruler==owner:continue
        if ruler is None:return False
        if not ((state.at_war and state.at_war(owner,ruler)) or
                (state.military_access and state.military_access(owner,ruler))):return False
    return True


def hostile(state,a,b):return a!=b and bool(state.at_war and state.at_war(a,b))


def apply_movement_fatigue(state,key,target):
    if state.registry is None:return
    effect=state.terrain(target) if state.terrain else {}
    cost=effect.get('movement_cost',1.) if isinstance(effect,dict) else effect
    movement_fatigue(state.registry.records[key],cost)


def dispatch_stack(state, source, target, amount, *, owner, turn, unit_days):
    """Queue adjacent friendly movement, committing only a complete unit selection."""
    if source not in state.territories or target not in state.territories:
        return False, 'Choose valid source and destination locations.'
    if source == target:
        return False, 'Source and destination must be different.'
    if not friendly(state, source, owner) or not friendly(state, target, owner):
        return False, 'Both locations must be owned and controlled by you.'
    if target not in state.neighbors.get(source, []):
        return False, 'Armies can only move between adjacent friendly locations.'
    maximum = max(0, int(state.armies.get(source, 0)))
    if not isinstance(amount, int) or isinstance(amount, bool) or not 1 <= amount <= maximum:
        return False, f'Choose between 1 and {maximum} regiments.'

    remaining = amount
    source_comp = state.composition.get(source, {})
    moved = {'infantry': 0, 'cavalry': 0, 'artillery': 0}
    for unit in SELECTION_PRIORITY:
        take = min(remaining, source_comp.get(unit, 0))
        moved[unit] = take
        remaining -= take
        if remaining <= 0:
            break
    if remaining:
        return False, COMPOSITION_ERROR
    travel_days = edge_travel_days(state,source,target,moved,unit_days)
    order = dict(source=source, target=target, owner=owner, composition=moved,
                 amount=amount, travel_days=travel_days, departure_turn=int(turn),
                 arrival_turn=int(turn) + travel_days)
    if state.registry is not None:
        state.registry.reconcile(state.territories, state.hosts, state.composition,
                                 state.orders, default_owner=owner, armies=state.armies)
        if len(state.registry.stationed.get(source,()))>1:
            return False, 'Select a specific army before moving from a multi-army province.'
        source_comp = state.composition[source]
        order['army_id'] = state.registry.depart(source, target, owner, moved, full=amount == maximum)
        apply_movement_fatigue(state,order['army_id'],target);order['morale_applied']=True
    for unit, count in moved.items():
        source_comp[unit] = source_comp.get(unit, 0) - count
    state.armies[source] -= amount
    state.orders.append(order)
    if state.registry is not None:
        state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return True, {**moved, 'travel_days': travel_days}


def resolve_arrivals(state, *, turn, unit_days, default_owner):
    """Land safely, schedule a timed return, or hold without crediting enemy troops.

    No implicit combat is launched by a friendly movement order. A blocked army
    retries its endpoint safety on subsequent daily passes and retains all units.
    """
    if state.campaign is not None:
        return state.campaign.process(state,turn=turn,unit_days=unit_days,default_owner=default_owner)
    if state.registry is not None:
        state.registry.reconcile(state.territories, state.hosts, state.composition,
                                 state.orders, default_owner=default_owner, armies=state.armies)
    remaining = []
    arrivals = []
    for order in state.orders:
        if int(order.get('arrival_turn', 10**12)) > int(turn):
            remaining.append(order)
            continue
        source, target = order.get('source'), order.get('target')
        owner = order.get('owner', default_owner)
        composition = order.get('composition', {})
        moved = {unit: max(0, int(composition.get(unit, 0))) for unit in unit_days}
        amount = sum(moved.values())
        if target not in state.composition:
            remaining.append(order)
            continue
        captured_from=None
        permitted=entry_permission(state,target,owner)
        # Older friendly-only services have no diplomacy callbacks.
        if permitted and state.registry is not None:
            defenders={key:state.registry.records[key].composition.copy()
                for key in state.registry.stationed.get(target,())
                if hostile(state,owner,state.registry.records[key].owner)}
            if defenders:
                if state.battle is None:
                    order['status']='engaged';remaining.append(order);continue
                moved,survivors=state.battle(moved,defenders,target,owner)
                for key,counts in survivors.items():state.registry.records[key].composition=counts
                order.update(composition=moved.copy(),amount=sum(moved.values()))
                state.registry.records[order['army_id']].composition=moved.copy()
                state.registry.project(state.territories,state.armies,state.composition,state.hosts)
                if not sum(moved.values()):
                    state.registry._retire(state.registry.records[order['army_id']]);continue
                if any(sum(counts.values()) for counts in survivors.values()):
                    order.update(status='engaged',arrival_turn=int(turn)+1)
                    remaining.append(order);continue
            ruler=state.hosts.get(target)
            if hostile(state,owner,ruler) and not (state.neutral_owner is not None and state.owners.get(target)==state.neutral_owner):
                if state.controllers is None:
                    permitted=False
                else:
                    captured_from=ruler;state.controllers[target]=owner
                    # No sovereignty transfer: occupation changes control only.
        if not permitted:
            if source in state.composition and entry_permission(state,source,owner):
                # Return is a new physical leg, never an instantaneous transfer.
                order.update(source=target, target=source, status='returning',
                             departure_turn=int(turn),
                             arrival_turn=int(turn) + max(1, int(order.get('travel_days', travel_days_for(moved, unit_days)))))
                if state.registry is not None and amount > 0:
                    record = state.registry.records[order['army_id']]
                    record.source, record.target = order['source'], order['target']
                    apply_movement_fatigue(state,record.army_id,order['target'])
            else:
                order['status'] = 'blocked'
            remaining.append(order)
            continue
        amount=sum(moved.values())
        survivor = None
        if state.registry is not None and amount > 0:
            survivor = state.registry.land(order['army_id'], target, state.hosts.get(target,owner),
                merge=False,visiting=state.hosts.get(target)!=owner)
            state.registry.project(state.territories,state.armies,state.composition,state.hosts)
        else:
            for unit,count in moved.items():state.composition[target][unit]=state.composition[target].get(unit,0)+count
            state.armies[target]=state.armies.get(target,0)+amount
        arrivals.append(Arrival(target, owner, amount, int(order.get('travel_days', 10)),
                                army_id=order.get('army_id'), surviving_army_id=survivor,captured_from=captured_from))
    state.orders[:] = remaining
    return arrivals


def dispatch_army(state, army_id, target, *, owner, turn, unit_days):
    """Dispatch one identified army after checking current destination diplomacy."""
    if state.registry is None: return False,'Army registry is required.'
    state.registry.reconcile(state.territories,state.hosts,state.composition,state.orders,owner,armies=state.armies)
    record=state.registry.records.get(army_id)
    if record is None or record.status not in ('stationed','visiting') or record.owner!=owner:
        return False,'Choose one of your stationary armies.'
    source=record.province
    if target not in state.territories or target not in state.neighbors.get(source,()):
        return False,'Choose an adjacent destination.'
    if not entry_permission(state,target,owner):
        return False,'Movement requires war or military access with the destination owner and controller.'
    moved=record.composition.copy();duration=edge_travel_days(state,source,target,moved,unit_days,army_id)
    state.registry.depart(source,target,owner,moved,full=True,army_id=army_id)
    apply_movement_fatigue(state,army_id,target)
    state.orders.append(dict(source=source,target=target,owner=owner,composition=moved,
        amount=sum(moved.values()),travel_days=duration,departure_turn=int(turn),
        arrival_turn=int(turn)+duration,army_id=army_id,morale_applied=True))
    state.registry.project(state.territories,state.armies,state.composition,state.hosts)
    return True,{**moved,'travel_days':duration}
