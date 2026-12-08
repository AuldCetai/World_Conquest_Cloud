"""Journal just the nested economy inputs that affect market capacity/centres.

Ordinary dict/list payloads and deep copies contain no journal metadata. All public
mutation routes are observed; unrelated unrest, goods and culture edits are free.
"""
from copy import deepcopy

class _Dict(dict):
    def update(self,*args,**kwargs):
        for k,v in dict(*args,**kwargs).items():self[k]=v
    def clear(self):
        for k in list(self):del self[k]
    def pop(self,k,*default):
        if k not in self:
            if default:return default[0]
            raise KeyError(k)
        value=self[k];del self[k];return value
    def popitem(self):
        if not self:raise KeyError('empty dictionary')
        k=next(reversed(self));return k,self.pop(k)
    def setdefault(self,k,default=None):
        if k not in self:self[k]=default
        return self[k]
    def __ior__(self,other):self.update(other);return self
    def __deepcopy__(self,memo):return deepcopy(dict(self),memo)

class _Buildings(list):
    def __init__(self,values,watch):super().__init__(values);self.watch=watch
    def __deepcopy__(self,memo):return deepcopy(list(self),memo)

def _list_mutation(name):
    operation=getattr(list,name)
    def mutate(self,*args,**kwargs):
        before='Market' in self
        try:return operation(self,*args,**kwargs)
        finally:
            if before!=('Market' in self):self.watch.revision+=1
    return mutate
for _name in ('append','extend','insert','remove','pop','clear','__setitem__','__delitem__','__iadd__','__imul__','reverse','sort'):
    setattr(_Buildings,_name,_list_mutation(_name))

class _Development(_Dict):
    def __init__(self,values,watch):super().__init__(values);self.watch=watch
    def __setitem__(self,k,v):
        old=self.get(k,0);dict.__setitem__(self,k,v)
        if k=='Infrastructure' and old!=v:self.watch.revision+=1
    def __delitem__(self,k):
        old=self[k];dict.__delitem__(self,k)
        if k=='Infrastructure' and old!=0:self.watch.revision+=1

def _signature(record):
    return ('Market' in record.get('buildings',()),record.get('development',{}).get('Infrastructure',0))

class _Record(_Dict):
    def __init__(self,values,watch):
        self.watch=watch;dict.__init__(self,values)
        for k in ('buildings','development'):
            if k in self:dict.__setitem__(self,k,self.wrap(k,self[k]))
    def wrap(self,k,v):
        if k=='buildings' and isinstance(v,list):return _Buildings(v,self.watch)
        if k=='development' and isinstance(v,dict):return _Development(v,self.watch)
        return v
    def __setitem__(self,k,v):
        relevant=k in ('buildings','development');before=_signature(self) if relevant else None
        dict.__setitem__(self,k,self.wrap(k,v))
        if relevant and before!=_signature(self):self.watch.revision+=1
    def __delitem__(self,k):
        relevant=k in ('buildings','development');before=_signature(self) if relevant else None
        dict.__delitem__(self,k)
        if relevant and before!=_signature(self):self.watch.revision+=1

class MarketInputs(_Dict):
    def __init__(self,values):
        self.revision=0;dict.__init__(self)
        for k,v in values.items():dict.__setitem__(self,k,_Record(v,self))
    def __setitem__(self,k,v):
        before=_signature(self[k]) if k in self else None
        dict.__setitem__(self,k,_Record(v,self))
        if before!=_signature(self[k]):self.revision+=1
    def __delitem__(self,k):dict.__delitem__(self,k);self.revision+=1

class _Values(list):
    def __init__(self,values,watch):super().__init__(values);self.watch=watch
    def __deepcopy__(self,memo):return deepcopy(list(self),memo)
def _values_mutation(name):
    operation=getattr(list,name)
    def mutate(self,*args,**kwargs):
        before=tuple(self)
        try:return operation(self,*args,**kwargs)
        finally:
            if before!=tuple(self):self.watch.revision+=1
    return mutate
for _name in ('append','extend','insert','remove','pop','clear','__setitem__','__delitem__','__iadd__','__imul__','reverse','sort'):
    setattr(_Values,_name,_values_mutation(_name))

class MapInputs(_Dict):
    """Observe map row/connection edits, including in-place neighbor list changes."""
    def __init__(self,values):
        self.revision=0;dict.__init__(self)
        for k,v in values.items():dict.__setitem__(self,k,self.wrap(v))
    @property
    def mutation_revision(self):return self.revision
    def wrap(self,v):return _Values(v,self) if isinstance(v,list) else v
    def __setitem__(self,k,v):
        changed=k not in self or self[k]!=v;dict.__setitem__(self,k,self.wrap(v))
        if changed:self.revision+=1
    def __delitem__(self,k):dict.__delitem__(self,k);self.revision+=1
