"""Journal nested compatibility-view writes without owning army entities."""
class UnitView(dict):
    def __init__(self,values,changed):super().__init__(values);self.changed=changed
    def __setitem__(self,key,value):
        if key not in self or self[key]!=value:super().__setitem__(key,value);self.changed()
    def __delitem__(self,key):super().__delitem__(key);self.changed()
    def update(self,*a,**k):
        for key,value in dict(*a,**k).items():self[key]=value
    def setdefault(self,key,value=None):
        if key not in self:self[key]=value
        return self[key]
    def pop(self,key,*default):
        if key not in self:
            if default:return default[0]
            raise KeyError(key)
        value=self[key];del self[key];return value
    def clear(self):
        for key in list(self):del self[key]
    def popitem(self):
        if not self:raise KeyError('empty view')
        key=next(reversed(self));return key,self.pop(key)
    def __ior__(self,other):self.update(other);return self

class CompositionView(UnitView):
    def __init__(self,values,changed):
        self.province_changed=changed
        super().__init__({},lambda:None)
        for key,value in values.items():dict.__setitem__(self,key,self.wrap(key,value))
    def wrap(self,key,value):
        return UnitView(value,lambda:self.province_changed(key)) if isinstance(value,dict) else value
    def __setitem__(self,key,value):
        if key not in self or self[key]!=value:
            dict.__setitem__(self,key,self.wrap(key,value));self.province_changed(key)
    def __delitem__(self,key):dict.__delitem__(self,key);self.province_changed(key)
