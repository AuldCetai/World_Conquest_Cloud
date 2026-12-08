"""Persistent movement routes, relationship bubbles and owner flags; no map text."""
import math
class MovementCanvasLayer:
    def __init__(self):self.reset()
    def reset(self):self.entries={}
    def refresh(self,canvas,orders,center,turn,zoom,pan,colors,owners,armies,default_owner,
                names=None,visible=True,strengths=None,at_war=None,is_allied=None,flag_photos=None,view=None):
        desired={};slots={}
        if visible:
            for index,order in sorted(enumerate(orders),key=lambda pair:str(pair[1].get('army_id',pair[0]))):
                source,target=order.get('source'),order.get('target')
                try:x1,y1=center(source);x2,y2=center(target)
                except (KeyError,TypeError):continue
                key=str(order.get('army_id',f'order-{index}'))
                if key in desired:key+=f'-{index}'
                x1,y1=x1*zoom+pan[0],y1*zoom+pan[1];x2,y2=x2*zoom+pan[0],y2*zoom+pan[1]
                start=int(order.get('departure_turn',turn));end=int(order.get('arrival_turn',turn))
                f=max(0,min(1,(turn-start)/max(1,end-start)))
                if order.get('status') in ('engaged','sieging','blocked'):f=1
                route=(source,target);slot=slots.get(route,0);slots[route]=slot+1
                offset=0 if slot==0 else ((slot+1)//2)*30*(1 if slot%2 else -1)
                distance=max(1,math.hypot(x2-x1,y2-y1))
                x=x1+(x2-x1)*f-(y2-y1)/distance*offset;y=y1+(y2-y1)*f+(x2-x1)/distance*offset
                owner=order.get('owner',default_owner)
                hostile=owner!=default_owner and bool(at_war and at_war(default_owner,owner))
                friendly=owner==default_owner or bool(is_allied and is_allied(default_owner,owner))
                color='#ef4444' if hostile else ('#20d65a' if friendly else '#9ca3af')
                coords=[x1,y1,x2,y2]
                for p in order.get('waypoints',[]):
                    try:wx,wy=center(p)
                    except (KeyError,TypeError):continue
                    coords.extend((wx*zoom+pan[0],wy*zoom+pan[1]))
                radius=14*max(1.,zoom**.5)
                if view is not None:
                    left,top,right,bottom=view
                    left=left*zoom+pan[0];right=right*zoom+pan[0]
                    top=top*zoom+pan[1];bottom=bottom*zoom+pan[1]
                    xs=coords[0::2]+[x-radius,x+radius];ys=coords[1::2]+[y-radius,y+radius]
                    if max(xs)<left or min(xs)>right or max(ys)<top or min(ys)>bottom:continue
                desired[key]=dict(line=tuple(coords),marker=(x-radius,y-radius,x+radius,y+radius),flag=(x,y),
                    color=color,photo=(flag_photos or {}).get(owner),route_visible=not order.get('hide_route',False))
        changed=False
        for key in set(self.entries)-set(desired):
            for item in self.entries.pop(key)['ids'].values():canvas.delete(item)
            changed=True
        for key,display in desired.items():
            entry=self.entries.get(key)
            if entry is None:
                tags=(f'movement_army_{key}',f'army_id_{key}')
                ids=dict(line=canvas.create_line(*display['line'],fill=display['color'],width=2,arrow='last',state='normal' if display['route_visible'] else 'hidden',tags=('movement_arrow',*tags)),
                    marker=canvas.create_oval(*display['marker'],fill=display['color'],outline='#d2bc86',width=1,tags=('moving_army_marker',*tags)),
                    flag=canvas.create_image(*display['flag'],image=display['photo'],anchor='center',tags=('moving_army_flag',*tags)))
                self.entries[key]=dict(ids=ids,display=display);changed=True
            elif entry['display']!=display:
                old=entry['display'];ids=entry['ids']
                for role in ('line','marker','flag'):
                    if old[role]!=display[role]:canvas.coords(ids[role],*display[role])
                if old['route_visible']!=display['route_visible']:canvas.itemconfigure(ids['line'],state='normal' if display['route_visible'] else 'hidden')
                if old['color']!=display['color']:
                    canvas.itemconfigure(ids['line'],fill=display['color']);canvas.itemconfigure(ids['marker'],fill=display['color'])
                if old['photo'] is not display['photo']:canvas.itemconfigure(ids['flag'],image=display['photo'])
                entry['display']=display;changed=True
        return changed
