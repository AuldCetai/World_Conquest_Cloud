"""Versioned scene deltas. Camera work never requests another simulation snapshot."""
from dataclasses import asdict
from .contracts import Appearance,Overlay,Snapshot

class Encoder:
    def __init__(self):self.previous=None
    def encode(self,snapshot):
        old=self.previous
        if old is not None and snapshot.revision<=old.revision:raise ValueError('Non-increasing scene revision')
        full=old is None or old.geometry_revision!=snapshot.geometry_revision or bool(old.visibility)!=bool(snapshot.visibility)
        appearances={p:asdict(a) for p,a in snapshot.appearances.items() if full or old.appearances.get(p)!=a}
        visibility={p:v for p,v in snapshot.visibility.items() if full or old.visibility.get(p)!=v}
        before={} if full else {o.id:o for o in old.overlays};after={o.id:o for o in snapshot.overlays}
        result=dict(type='scene',full=full,geometry_revision=snapshot.geometry_revision,revision=snapshot.revision,
                    base_revision=None if full else old.revision,appearances=appearances,visibility=visibility,
                    overlays=[asdict(o) for key,o in after.items() if before.get(key)!=o],remove=list(before.keys()-after.keys()),options=dict(snapshot.options),bindings=dict(snapshot.bindings),inspected=snapshot.inspected,label_scale=snapshot.label_scale)
        if full or old.country_names!=snapshot.country_names:result["country_names"]=dict(snapshot.country_names)
        if full or old.geographic_labels!=snapshot.geographic_labels:result["geographic_labels"]=dict(snapshot.geographic_labels)
        self.previous=snapshot
        return result

class Decoder:
    def __init__(self,geometry):self.geometry=geometry;self.snapshot=None
    def apply(self,message):
        if message['geometry_revision']!=self.geometry.revision:raise ValueError('Geometry revision mismatch')
        old=self.snapshot
        if not message['full'] and (old is None or message['base_revision']!=old.revision):raise ValueError('Out-of-order scene delta')
        if old is not None and message['revision']<=old.revision:raise ValueError('Stale scene revision')
        appearances={} if message['full'] else dict(old.appearances)
        visibility={} if message['full'] else dict(old.visibility)
        overlays={} if message['full'] else {o.id:o for o in old.overlays}
        appearances.update({p:Appearance(**a) for p,a in message['appearances'].items()})
        visibility.update(message['visibility'])
        if appearances.keys()!={p.id for p in self.geometry.provinces}:raise ValueError('Incomplete scene')
        for key in message['remove']:overlays.pop(key,None)
        for values in message['overlays']:
            item=Overlay(**values);overlays[item.id]=item
        snapshot=Snapshot(self.geometry.revision,message['revision'],appearances,visibility,tuple(overlays.values()),message.get('options',{}),message.get('bindings',{}),message.get('inspected'),message.get('country_names',{} if message['full'] else old.country_names),message.get('label_scale',1.),message.get('geographic_labels',{} if message['full'] else old.geographic_labels))
        self.snapshot=snapshot
        return snapshot
