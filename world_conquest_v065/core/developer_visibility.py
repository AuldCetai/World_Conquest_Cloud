"""Session-only presentation override; exploration and saved intelligence stay real."""
class RevealedIntelligence:
    def __init__(self,base,territories):
        self.base=base;self.territories=territories;self.known=set(territories);self.visible=set(territories)
    @property
    def initialized(self):return self.base.initialized
    @property
    def revision(self):return self.base.revision
    def update(self,*args,**kwargs):return self.base.update(*args,**kwargs)
    def observe_ownership(self,*args,**kwargs):return self.base.observe_ownership(*args,**kwargs)
    def displayed_owner(self,province,owners):return owners.get(province)
    def displayed_controller(self,province,controllers,owners):return controllers.get(province,owners.get(province))
    def army_visible(self,*args,**kwargs):return True
    def to_payload(self):return self.base.to_payload()

def presentation_intelligence(current,territories,reveal):
    base=current.base if isinstance(current,RevealedIntelligence) else current
    if not reveal:return base
    if isinstance(current,RevealedIntelligence) and current.territories is territories:return current
    return RevealedIntelligence(base,territories)
