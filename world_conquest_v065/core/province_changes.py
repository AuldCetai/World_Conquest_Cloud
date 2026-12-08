"""Explicit province change notifications plus periodic comparison audits."""

class ChangeTrackedDict(dict):
    def __init__(self, values, feed, field):
        super().__init__(values); self.feed=feed; self.field=field
        self.mutation_revision=0;self.group_context=None;self.groups={};self.group_builds=0
    def __setitem__(self,key,value):
        if key not in self or self[key]!=value:
            super().__setitem__(key,value);self.mutation_revision+=1; self.feed.mark(key,self.field)
    def __delitem__(self,key):
        super().__delitem__(key);self.mutation_revision+=1; self.feed.mark(key,self.field)
    def grouped_by_owner(self,provinces):
        context=(id(provinces),len(provinces),getattr(provinces,"mutation_revision",None),self.mutation_revision)
        if not hasattr(provinces,"mutation_revision") or context!=self.group_context:
            groups={}
            for province in provinces:groups.setdefault(self.get(province),[]).append(province)
            self.groups={owner:tuple(names) for owner,names in groups.items()}
            self.group_context=context;self.group_builds+=1
        return self.groups
    def update(self,*args,**kwargs):
        for key,value in dict(*args,**kwargs).items(): self[key]=value
    def clear(self):
        for key in list(self): del self[key]
    def pop(self,key,*default):
        if key not in self:
            if default:return default[0]
            raise KeyError(key)
        value=self[key]; del self[key]; return value
    def popitem(self):
        if not self:raise KeyError('empty dictionary')
        key=next(reversed(self)); return key,self.pop(key)
    def setdefault(self,key,default=None):
        if key not in self:self[key]=default
        return self[key]
    def __ior__(self,other):self.update(other);return self


class ProvinceChangeFeed:
    def __init__(self,audit_interval=32):
        self.pending=set();self.revisions={};self.revision=0;self.force_full=True
        self.listeners=[]
        self.calls=0;self.audit_interval=audit_interval;self.context=None;self.movement=None
        self.stats=dict(snapshots=0,full_checks=0,targeted_checks=0)
    def mark(self,province,field='explicit'):
        self.pending.add(province);self.revision+=1
        self.revisions[field]=self.revisions.get(field,0)+1
        for callback in tuple(self.listeners):callback(province,field)
    def bind(self,values,field):
        if isinstance(values,ChangeTrackedDict) and values.feed is self:return values,False
        self.force_full=True;self.revision+=1;self.revisions[field]=self.revisions.get(field,0)+1
        return ChangeTrackedDict(values,self,field),True
    def full_check(self,context):
        self.calls+=1
        full=self.force_full or context!=self.context or self.calls%self.audit_interval==0
        self.context=context
        if full:self.stats['full_checks']+=1
        else:self.stats['targeted_checks']+=1
        return full
