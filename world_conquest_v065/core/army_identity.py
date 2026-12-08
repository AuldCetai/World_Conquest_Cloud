"""Authoritative army identities with controller-garrison compatibility views.

Legacy aggregate writes become entity deltas at reconciliation boundaries;
visiting and moving troops retain their own ownership and identities.
No UI, filesystem, randomness or clock.
"""
from dataclasses import dataclass, asdict, field
from core.regiments import REGIMENT_SIZE,FORMATIONS,regiment_counts,validate_regiments

UNITS = ('infantry', 'cavalry', 'artillery')


def units(record):
    return {unit: max(0, int(record.get(unit, 0))) for unit in UNITS}


@dataclass
class ArmyRecord:
    army_id: str
    name: str
    owner: int
    composition: dict
    status: str
    province: str | None = None
    source: str | None = None
    target: str | None = None
    parent_id: str | None = None
    merged_into: str | None = None
    regiments: list = field(default_factory=list)
    formation: str = "line"


class ArmyRegistry:
    def __init__(self):
        self.records = {}
        self.next_id = 1
        self.next_regiment_id = 1
        self.stationed = {}
        self._projected = None
        self._projected_owners = {}
        self._aggregate_import = True
        self.changed_provinces = set()
        self._visual_states = {}
        self._legacy_dirty=set()
        self._journal_context=None
        self.projection_stats=dict(full=0,targeted=0,province_writes=0)

    def bind_journal(self,territories,owners,armies,composition):
        """Called only after main runtime installs nested/scalar write journals."""
        context=tuple(map(id,(territories,owners,armies,composition)))
        if context!=self._journal_context:
            self._journal_context=context
            self._legacy_dirty.update(territories)

    def _new(self, owner, composition, status, **location):
        army_id = f'army-{self.next_id:06d}'
        while army_id in self.records:
            self.next_id += 1
            army_id = f'army-{self.next_id:06d}'
        number = self.next_id
        self.next_id += 1
        record = ArmyRecord(army_id, f'Army {number}', owner, units(composition), status, **location)
        record.regiments=self._new_regiments(record.composition)
        self.records[army_id] = record
        return record

    def _new_regiments(self,counts):
        result=[]
        for unit in UNITS:
            for _ in range(counts.get(unit,0)):
                result.append(dict(regiment_id=f'reg-{self.next_regiment_id:08d}',unit=unit,
                    men=REGIMENT_SIZE,morale=1.,fortitude=1.))
                self.next_regiment_id+=1
        return result

    def _sync_regiments(self,record):
        for unit in UNITS:
            live=[r for r in record.regiments if r['unit']==unit and r['men']>0]
            target=record.composition.get(unit,0)
            if len(live)>target:
                for r in sorted(live,key=lambda r:(r['men'],r['regiment_id']))[:len(live)-target]:r['men']=0;r['morale']=0.
            elif len(live)<target:record.regiments.extend(self._new_regiments({unit:target-len(live)}))

    def detach_regiments(self,record,counts):
        selected=[]
        for unit in UNITS:
            selected.extend([r for r in record.regiments if r['unit']==unit and r['men']>0][:counts.get(unit,0)])
        ids={r['regiment_id'] for r in selected}
        record.regiments=[r for r in record.regiments if r['regiment_id'] not in ids]
        return selected

    @staticmethod
    def _retire(record, merged_into=None):
        record.status = 'merged' if merged_into is not None else 'disbanded'
        record.composition = dict.fromkeys(UNITS, 0)
        record.province = record.source = record.target = None
        record.merged_into = merged_into
        for regiment in record.regiments:regiment['men']=0;regiment['morale']=0.

    def primary_id(self, province):
        ids = self.stationed.get(province, ())
        return ids[0] if ids else None

    def _index(self):
        previous=self.stationed
        self.stationed = {}
        for record in sorted(self.records.values(), key=lambda item: int(item.army_id[5:])):
            if record.status in ('stationed','visiting'):
                if not sum(record.composition.values()):
                    self._retire(record)
                else:
                    self.stationed.setdefault(record.province, []).append(record.army_id)
        self.changed_provinces.update(province for province in set(previous)|set(self.stationed)
                                      if previous.get(province)!=self.stationed.get(province))

    def create_army(self, owner, composition, province, name=None, parent_id=None, visiting=False):
        if type(owner) is not int or owner < 0 or not isinstance(province,str) or not province:
            raise ValueError('Invalid army owner/location')
        if (not isinstance(composition,dict) or set(composition)-set(UNITS)
                or any(type(value) is not int or value < 0 for value in composition.values())
                or not sum(composition.values())):
            raise ValueError('An army must contain valid nonempty unit counts')
        if self._projected is not None and (province not in self._projected
                or (not visiting and province in self._projected_owners and self._projected_owners[province]!=owner)):
            raise ValueError('Army owner/location does not match the current province')
        if name is not None and (not isinstance(name,str) or not name.strip()):
            raise ValueError('Invalid army name')
        if parent_id is not None and parent_id not in self.records:
            raise ValueError('Unknown parent army')
        record = self._new(owner,composition,'visiting' if visiting else 'stationed',province=province,parent_id=parent_id)
        if name is not None: record.name = name
        self._aggregate_import = False
        self._index()
        return record.army_id

    def project(self, territories, armies, composition, owners=None):
        """Publish legacy aggregate views from authoritative stationed entities."""
        for record in self.records.values():self._sync_regiments(record)
        self._index()
        context=(id(territories),len(territories),getattr(territories,'mutation_revision',None))
        full=self._projected is None or context!=getattr(self,'_projection_context',None)
        if not hasattr(territories,'mutation_revision') and self._projected is not None:
            full=full or self._projected.keys()!=territories.keys()
        active=set(self.stationed)|set(self._visual_states)|self._legacy_dirty
        totals={province:dict.fromkeys(UNITS,0) for province in (territories if full else active) if province in territories}
        for province, ids in self.stationed.items():
            if province not in totals:
                raise ValueError('Army location is outside the current map')
            for army_id in ids:
                if self.records[army_id].status=='visiting':continue
                if owners is not None and owners.get(province)!=self.records[army_id].owner:
                    raise ValueError('Army entity ownership does not match the province')
                for unit in UNITS: totals[province][unit] += self.records[army_id].composition[unit]
        if full:
            for province in list(armies):
                if province not in territories: armies.pop(province)
            for province in list(composition):
                if province not in territories: composition.pop(province)
        for province, counts in totals.items():
            if armies.get(province)!=sum(counts.values()):armies[province] = sum(counts.values())
            if composition.get(province)!=counts:
                composition[province] = counts.copy();self.projection_stats['province_writes']+=1
        visual={province:tuple((key,self.records[key].owner,self.records[key].name,
            tuple(self.records[key].composition.items()),self.records[key].formation,
            tuple((r['regiment_id'],r['men'],r['morale'],r['fortitude']) for r in self.records[key].regiments)) for key in ids) for province,ids in self.stationed.items()}
        self.changed_provinces.update(province for province in set(visual)|set(self._visual_states)
            if visual.get(province)!=self._visual_states.get(province))
        self._visual_states=visual
        if full:self._projected={}
        self._projected.update({province:counts.copy() for province,counts in totals.items()})
        self._projection_context=context
        self.projection_stats['full' if full else 'targeted']+=1
        self._legacy_dirty.clear()
        if owners is not None: self._projected_owners = dict(owners)
        self._aggregate_import = False

    def _legacy_delta(self, province, owner, before, after):
        ids = [key for key in self.stationed.get(province, []) if self.records[key].owner==owner and self.records[key].status=='stationed']
        gains = {unit:max(0,after[unit]-before[unit]) for unit in UNITS}
        if sum(gains.values()):
            if ids:
                for unit in UNITS: self.records[ids[0]].composition[unit] += gains[unit]
            else:
                record = self._new(owner,gains,'stationed',province=province)
                ids = [record.army_id]
                self.stationed[province] = ids
        # Existing aggregate-only combat cannot identify an individual victim;
        # allocate each type loss to oldest IDs first, retaining other identities.
        for unit in UNITS:
            loss = max(0,before[unit]-after[unit])
            for army_id in ids:
                record = self.records[army_id]
                take = min(loss,record.composition[unit])
                record.composition[unit] -= take; loss -= take
                if not loss: break

    def reconcile(self, territories, owners, composition, orders, default_owner, armies=None):
        """Translate legacy writes as deltas, then project entity totals.

        Schema-2 first load trusts entities; schema-1/absent metadata imports the
        old aggregates once. Ordinary normalization never coalesces co-located IDs.
        """
        journal=self._journal_context==tuple(map(id,(territories,owners,armies,composition))) and self._projected is not None
        candidates=set(self._legacy_dirty) if journal else set(territories)
        # Topology changes are migration boundaries, not incremental candidates.
        if self._projected is not None and len(self._projected)!=len(territories):candidates=set(territories)
        incoming = {province:units(composition[province]) if province in composition
                    else (self._projected.get(province,dict.fromkeys(UNITS,0)).copy() if self._projected is not None
                          else dict(infantry=max(0,int((armies or {}).get(province,0))),cavalry=0,artillery=0))
                    for province in candidates if province in territories}
        self._index()
        importing = self._projected is None and self._aggregate_import
        for record in list(self.records.values()):
            if record.status=='visiting' and record.province not in territories:self._retire(record)
            if record.status=='visiting' and record.owner==owners.get(record.province):record.status='stationed'
            if record.status == 'stationed' and (record.province not in territories
                    or record.owner != owners.get(record.province)):
                self._retire(record)
        self._index()
        for province in sorted(incoming):
            counts = incoming[province]
            if importing:
                ids = self.stationed.get(province, [])
                if ids:
                    self.records[ids[0]].composition = counts.copy()
                elif sum(counts.values()):
                    record=self._new(owners[province],counts,'stationed',province=province)
                    self.stationed[province]=[record.army_id]
            elif self._projected is not None:
                before = self._projected.get(province,dict.fromkeys(UNITS,0))
                if self._projected_owners.get(province) != owners.get(province):
                    before = dict.fromkeys(UNITS,0)
                self._legacy_delta(province,owners[province],before,counts)
        claimed = set()
        for order in orders:
            current = units(order.get('composition', {}))
            if not sum(current.values()): continue
            owner = order.get('owner', default_owner)
            source, target = order.get('source'), order.get('target')
            hint = order.get('army_id')
            record = self.records.get(hint) if isinstance(hint,str) else None
            if (record is None or record.status != 'moving' or hint in claimed
                    or record.owner != owner or record.source != source or record.target != target):
                record = self._new(owner,current,'moving',source=source,target=target)
            else: record.composition = current
            order['army_id'] = record.army_id; claimed.add(record.army_id)
        for record in self.records.values():
            if record.status == 'moving' and record.army_id not in claimed: self._retire(record)
        self.project(territories,armies if armies is not None else {},composition,owners)

    def depart(self, source, target, owner, moved, full, army_id=None):
        ids = self.stationed.get(source,())
        if army_id is None:
            if len(ids)!=1: raise ValueError('Select an individual army')
            army_id=ids[0]
        record=self.records[army_id]
        if record.status not in ('stationed','visiting') or record.province!=source or record.owner!=owner:
            raise ValueError('Army is not available at the source')
        if any(moved.get(unit,0)<0 or moved.get(unit,0)>record.composition[unit] for unit in UNITS):
            raise ValueError('Army does not contain the requested units')
        if full:
            if units(moved)!=record.composition: raise ValueError('Full departure must move the whole army')
            record.status='moving';record.province=None
            record.source,record.target=source,target
        else:
            regiments=self.detach_regiments(record,moved);formation=record.formation
            for unit in UNITS: record.composition[unit]-=moved.get(unit,0)
            record=self._new(owner,moved,'moving',source=source,target=target,parent_id=record.army_id)
            record.regiments=regiments;record.formation=formation
        self._index()
        return record.army_id

    def land(self, army_id, destination, effective_owner, composition=None, merge=True, visiting=False):
        incoming=self.records[army_id]
        if incoming.owner!=effective_owner and not visiting: raise ValueError('Cannot land in another owner army')
        survivor_id=self.primary_id(destination) if merge else None
        if survivor_id is None:
            incoming.status='visiting' if visiting else 'stationed';incoming.province=destination
            incoming.source=incoming.target=None;survivor=incoming
        else:
            survivor=self.records[survivor_id]
            if survivor.owner!=incoming.owner: raise ValueError('Cannot merge enemy armies')
            for unit in UNITS: survivor.composition[unit]+=incoming.composition[unit]
            survivor.regiments.extend(incoming.regiments);incoming.regiments=[]
            self._retire(incoming,merged_into=survivor.army_id)
        self._index()
        return survivor.army_id

    def validate_aggregate_views(self, territories, owners, armies, composition, orders):
        """Reject inconsistent schema-2 saves before replacing live game state."""
        if self._aggregate_import: return
        if not isinstance(composition,dict) or not isinstance(orders,list) or any(not isinstance(o,dict) for o in orders):
            raise ValueError('Invalid army aggregate/order containers')
        totals={province:dict.fromkeys(UNITS,0) for province in territories}
        for record in self.records.values():
            if record.status in ('stationed','visiting'):
                if record.status=='visiting':
                    if record.province not in territories:raise ValueError('Visitor is outside the map')
                    continue
                if record.province not in territories or owners.get(record.province)!=record.owner:
                    raise ValueError('Army entity ownership/location does not match the map')
                for unit in UNITS:totals[record.province][unit]+=record.composition[unit]
        for province,counts in totals.items():
            if armies.get(province)!=sum(counts.values()) or units(composition.get(province,{}))!=counts:
                raise ValueError('Army entities do not match saved aggregate totals')
        linked=set()
        for order in orders:
            if not sum(units(order.get('composition',{})).values()):continue
            key=order.get('army_id');record=self.records.get(key) if isinstance(key,str) else None
            if (record is None or record.status!='moving' or key in linked
                    or record.source!=order.get('source') or record.target!=order.get('target')
                    or record.owner!=order.get('owner') or record.composition!=units(order.get('composition',{}))):
                raise ValueError('Army entity and movement order disagree')
            linked.add(key)
        if linked!={r.army_id for r in self.records.values() if r.status=='moving'}:
            raise ValueError('Unlinked moving army entity')

    def resolve_id(self, army_id):
        seen = set()
        while army_id in self.records and self.records[army_id].merged_into is not None:
            if army_id in seen:
                raise ValueError('Cyclic army merge lineage')
            seen.add(army_id)
            army_id = self.records[army_id].merged_into
        return army_id if army_id in self.records else None

    def to_payload(self):
        return dict(schema_version=4, next_id=self.next_id,next_regiment_id=self.next_regiment_id,
                    records={key: asdict(record) for key, record in self.records.items()})

    @classmethod
    def from_payload(cls, payload):
        registry = cls()
        if payload is None:raise ValueError('Army registry is required')
        if not isinstance(payload, dict) or type(payload.get('schema_version')) is not int or payload['schema_version']!=4:
            raise ValueError('Unsupported army registry schema')
        registry._aggregate_import = False
        raw = payload.get('records')
        counter = payload.get('next_id')
        if not isinstance(raw, dict) or type(counter) is not int or counter < 1:
            raise ValueError('Invalid army registry records/counter')
        maximum = 0
        seen_regiments=set()
        if type(payload.get('next_regiment_id')) is not int or payload['next_regiment_id']<1:raise ValueError('Invalid regiment counter')
        registry.next_regiment_id=payload['next_regiment_id']
        for army_id, entry in raw.items():
            if not isinstance(army_id, str) or not army_id.startswith('army-'):
                raise ValueError('Invalid army ID')
            suffix = army_id[5:]
            if not suffix.isascii() or not suffix.isdigit() or int(suffix) < 1 or army_id != f'army-{int(suffix):06d}':
                raise ValueError('Invalid army ID')
            if not isinstance(entry, dict) or entry.get('army_id') != army_id:
                raise ValueError('Army registry key/ID mismatch')
            owner, name, status, counts = (entry.get(key) for key in ('owner','name','status','composition'))
            if (type(owner) is not int or owner < 0 or not isinstance(name, str) or not name
                    or status not in ('stationed','visiting','moving','merged','disbanded')
                    or not isinstance(counts, dict) or set(counts) != set(UNITS)
                    or any(type(counts.get(unit)) is not int or counts[unit] < 0 for unit in UNITS)):
                raise ValueError('Invalid army record')
            location = {key: entry.get(key) for key in ('province','source','target','parent_id','merged_into')}
            if any(value is not None and not isinstance(value, str) for value in location.values()):
                raise ValueError('Invalid army location/lineage')
            if status in ('stationed','visiting') and (not location['province'] or location['source'] is not None or location['target'] is not None):
                raise ValueError('Invalid stationed army location')
            if status == 'moving' and (location['province'] is not None or not location['source'] or not location['target']):
                raise ValueError('Invalid moving army location')
            if (status == 'merged') != (location['merged_into'] is not None):
                raise ValueError('Invalid merged army reference')
            if status in ('merged','disbanded') and (sum(counts.values()) or location['province'] is not None):
                raise ValueError('Inactive army contains troops/location')
            record = ArmyRecord(army_id,name,owner,units(counts),status,**location)
            record.regiments=entry.get('regiments');record.formation=entry.get('formation','line')
            validate_regiments(record.regiments,seen_regiments)
            if record.formation not in FORMATIONS or regiment_counts(record.regiments)!=record.composition:
                raise ValueError('Regiment totals/formation mismatch')
            registry.records[army_id] = record
            maximum = max(maximum,int(suffix))
            if status in ('stationed','visiting'):
                registry.stationed.setdefault(record.province,[]).append(army_id)
        for record in registry.records.values():
            for reference in (record.parent_id,record.merged_into):
                if reference is not None and (reference not in registry.records or reference == record.army_id):
                    raise ValueError('Invalid army lineage reference')
            if record.parent_id is not None and int(record.parent_id[5:]) >= int(record.army_id[5:]):
                raise ValueError('Invalid army parent chronology')
            registry.resolve_id(record.army_id)
        registry._index()
        registry.next_id = max(counter,maximum+1)
        if seen_regiments:registry.next_regiment_id=max(registry.next_regiment_id,max(int(key[4:]) for key in seen_regiments)+1)
        return registry
