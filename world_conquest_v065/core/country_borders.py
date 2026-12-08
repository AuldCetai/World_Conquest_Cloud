"""Cached land adjacency and independently retained international Canvas borders."""
from collections import defaultdict
from hashlib import sha1


def shared_land_segments(geometry,territories):
    from core.geometry_display import land_outline_segments
    return {edge:names for edge,names in land_outline_segments(geometry,territories).items() if len(names)==2}



class CountryBorderLayer:
    def __init__(self):
        self.geometry_key=None;self.segments={};self.by_province={};self.reset()
    def reset(self):self.items={};self.owners=None;self.explored=None;self.context=None;self.pan=None
    def prepare(self,geometry,territories):
        key=(id(geometry),id(territories))
        if key==self.geometry_key:return
        self.geometry_key=key;self.raw_segments=shared_land_segments(geometry,territories)
        self.owners=None
    def valid(self,canvas):
        return not self.items or all(canvas.type(item)=='line' for item in next(iter(self.items.values())))
    def refresh(self,canvas,geometry,territories,owners,zoom,pan,enabled=True,dirty=None,view=None,explored=None,translated=False):
        old_key=self.geometry_key;self.prepare(geometry,territories)
        known=frozenset(explored) if explored is not None else None
        topology_changed=self.owners!=owners or known!=self.explored
        if topology_changed:
            active={edge:tuple(sorted((owners.get(a),owners.get(b)),key=str)) for edge,(a,b) in self.raw_segments.items()
                if owners.get(a)!=owners.get(b) and (known is None or a in known and b in known)}
            self.segments=joined_land_paths(active)
            self.path_tags={path:'country_path_'+sha1(repr(path).encode()).hexdigest()[:16] for path in self.segments}
            self.owners=dict(owners);self.explored=known
            for path in self.items.keys()-self.segments.keys():
                for item in self.items.pop(path):canvas.delete(item)
        context=(zoom,bool(enabled),self.geometry_key,view)
        full=old_key!=self.geometry_key or self.context!=context
        if not full and self.pan is not None and tuple(pan)!=self.pan and not translated:
            for ids in self.items.values():
                for item in ids:canvas.move(item,pan[0]-self.pan[0],pan[1]-self.pan[1])
        candidates=set(self.segments) if full or topology_changed or dirty is None else set()
        if full:
            for ids in self.items.values():
                for item in ids:canvas.delete(item)
            self.items={}
        membership_changed=full
        for edge in sorted(candidates):
            a,b=self.segments[edge];visible=enabled
            # Include the complete stroke at viewport edges, not just its centreline.
            padding=1.8/zoom
            if view and (max(p[0] for p in edge)<view[0]-padding or min(p[0] for p in edge)>view[2]+padding
                    or max(p[1] for p in edge)<view[1]-padding or min(p[1] for p in edge)>view[3]+padding):visible=False
            if not visible:
                membership_changed=membership_changed or edge in self.items
                for item in self.items.pop(edge,()):canvas.delete(item)
            elif edge not in self.items:
                membership_changed=True
                coords=tuple(value*zoom+pan[axis] for point in edge for axis,value in enumerate(point))
                tags=('country_border',f'country_edge_{a}_{b}',self.path_tags[edge])
                self.items[edge]=(
                    canvas.create_line(*coords,fill='#111820',width=3.6,capstyle="round",joinstyle='round',tags=tags),
                    canvas.create_line(*coords,fill='#f3e4b5',width=1.6,capstyle="round",joinstyle='round',tags=tags))
        self.context=context;self.pan=tuple(pan)
        if membership_changed:
            for edge in sorted(self.items):
                for item in self.items[edge]:canvas.tag_raise(item)
        canvas.tag_raise('country_border')


def joined_land_paths(segments):
    """Join only degree-two vertices within the same province pair, without moving points."""
    groups=defaultdict(dict)
    for edge,pair in segments.items():groups[pair][edge]=True
    result={}
    for pair,edges in sorted(groups.items(),key=lambda item:repr(item[0])):
        adjacent=defaultdict(set)
        for a,b in edges:adjacent[a].add(b);adjacent[b].add(a)
        remaining=set(edges)
        def walk(start,end):
            path=[start,end];remaining.remove(tuple(sorted((start,end))))
            while len(adjacent[end])==2:
                choices=sorted(n for n in adjacent[end] if tuple(sorted((end,n))) in remaining)
                if not choices:break
                following=choices[0];remaining.remove(tuple(sorted((end,following))))
                path.append(following);end=following
            result[tuple(path)]=pair
        for start in sorted(p for p in adjacent if len(adjacent[p])!=2):
            for end in sorted(adjacent[start]):
                if tuple(sorted((start,end))) in remaining:walk(start,end)
        while remaining:walk(*min(remaining))
    return result
