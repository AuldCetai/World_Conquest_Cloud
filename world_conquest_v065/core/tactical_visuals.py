"""Persistent fort, current-battle and predicted-contact map items."""
from core.army_presence import physical_armies

class TacticalCanvasLayer:
    def __init__(self):self.reset()
    def reset(self):self.entries={}
    def refresh(self,canvas,forts,battles,predicted,center,zoom,pan,markets=()):
        desired={}
        for role,provinces in (('fort',forts),('battle',battles),('expected_battle',predicted),('market',markets)):
            for province in sorted(provinces):
                x,y=center(province);x=x*zoom+pan[0];y=y*zoom+pan[1]
                # Distinct offsets keep fort and combat glyphs separately clickable.
                x+= {'fort':-13,'battle':0,'expected_battle':13,'market':16}[role]
                y+= {'fort':13,'battle':-16,'expected_battle':-16,'market':15}[role]
                text={'fort':'F','battle':'X','expected_battle':'!','market':'M'}[role]
                desired[(role,province)]=(x,y,text)
        membership_changed=set(self.entries)!=set(desired)
        for key in self.entries.keys()-desired.keys():
            for item in self.entries[key]['ids']:canvas.delete(item)
        self.entries={key:value for key,value in self.entries.items() if key in desired}
        for key,display in desired.items():
            role,province=key;x,y,text=display
            if key not in self.entries:
                tags=(f'{role}_marker',f'tactical_province_{province}')
                parts=glyph_parts(role,x,y)
                ids=tuple(getattr(canvas,'create_'+kind)(*coords,tags=tags,**options) for kind,coords,options in parts)
                self.entries[key]=dict(ids=ids,display=display)
            elif self.entries[key]['display']!=display:
                for item,(_,coords,_) in zip(self.entries[key]['ids'],glyph_parts(role,x,y)):canvas.coords(item,*coords)
                self.entries[key]['display']=display
        if membership_changed:
            # New retained glyphs must occupy the same order as a full rebuild,
            # including overlapping market centres in dense regional maps.
            for key in sorted(self.entries):
                for item in self.entries[key]['ids']:canvas.tag_raise(item)


def glyph_parts(role,x,y):
    """Two persistent vector parts, legible at every zoom without image uploads."""
    bronze='#d2bc86';red='#ff6961';ink='#17232e'
    if role=='fort':
        castle=(-7,7,-7,-7,-3,-7,-3,-3,0,-3,0,-7,4,-7,4,-3,7,-3,7,7)
        points=tuple(v+(x if i%2==0 else y) for i,v in enumerate(castle))
        return (('polygon',points,dict(fill=bronze,outline=ink,width=1.3)),
                ('rectangle',(x-2,y+1,x+2,y+7),dict(fill=ink,outline=ink)))
    if role=='expected_battle':
        return (('polygon',(x,y-9,x+8,y,x,y+9,x-8,y),dict(fill=ink,outline=red,width=1.5)),
                ('text',(x,y),dict(text='!',fill=red,font=('Arial',10,'bold'))))
    if role=='battle':
        return (('oval',(x-9,y-9,x+9,y+9),dict(fill=ink,outline=red,width=1.5)),
                ('text',(x,y),dict(text='X',fill=red,font=('Arial',10,'bold'))))
    return (('rectangle',(x-8,y-8,x+8,y+8),dict(fill=ink,outline=bronze,width=1.5)),
            ('text',(x,y),dict(text='M',fill=bronze,font=('Arial',9,'bold'))))


def tactical_contacts(registry,orders,at_war,visible=None):
    residents={province:{registry.records[k].owner for k in keys if visible is None or visible(k)} for province,keys in physical_armies(registry,orders).items()}
    battles={p for p,owners in residents.items() if any(at_war(a,b) for a in owners for b in owners if a!=b)}
    arrivals={}
    for order in orders:
        if visible is not None and not visible(order.get('army_id')):continue
        if order.get('status') in ('engaged','sieging','blocked'):continue
        arrivals.setdefault(order['target'],set()).add(order['owner'])
    predicted={p for p,owners in arrivals.items() if any(at_war(a,b) for a in owners for b in residents.get(p,set())|owners if a!=b)}
    return battles,predicted
