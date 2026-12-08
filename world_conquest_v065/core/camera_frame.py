"""Retained camera coverage, Canvas reconciliation and bounded idle work."""
from collections import defaultdict, deque
from itertools import islice


class ViewportLayout:
    """Never publish a transient one-pixel frame; coalesce settled resize paints."""
    def __init__(self, widget, draw):
        self.widget=widget;self.draw=draw;self.painted_size=None
        self.pending=None;self.requested=False;self.deferred=False

    def size(self):return self.widget.winfo_width(),self.widget.winfo_height()

    def ready(self):
        self.requested=True
        valid=min(self.size())>1
        if not valid:self.deferred=True
        return valid

    def painted(self):self.painted_size=self.size();self.deferred=False

    def request(self):
        if not self.requested or min(self.size())<=1 or (self.size()==self.painted_size and not self.deferred):return
        if self.pending is None:self.pending=self.widget.after_idle(self._flush)

    def _flush(self):
        self.pending=None
        if min(self.size())>1 and (self.size()!=self.painted_size or self.deferred):self.draw()


class CameraFrame:
    def __init__(self, padding=None, safety=None):
        from core.graphics_budget import BUDGET
        self.padding = BUDGET["camera_padding"] if padding is None else padding
        self.safety = BUDGET["camera_safety"] if safety is None else safety
        self.context = None
        self.bounds = None
        self.rendered_pan = None

    def select(self, context, viewport, zoom, map_bounds=None):
        context=(context,map_bounds)
        margin = self.safety / zoom
        needed = (viewport[0]-margin, viewport[1]-margin,
                  viewport[2]+margin, viewport[3]+margin)
        if map_bounds is not None:needed=clip_bounds(needed,map_bounds)
        if self.context != context or not contains(self.bounds, needed):
            pad = self.padding / zoom
            self.bounds = (viewport[0]-pad, viewport[1]-pad,
                           viewport[2]+pad, viewport[3]+pad)
            if map_bounds is not None:self.bounds=clip_bounds(self.bounds,map_bounds)
            self.context = context
        return self.bounds


def clip_bounds(bounds,world):
    return (max(world[0],min(world[2],bounds[0])),max(world[1],min(world[3],bounds[1])),
            max(world[0],min(world[2],bounds[2])),max(world[1],min(world[3],bounds[3])))


def contains(outer, inner):
    return outer is not None and (outer[0] <= inner[0] and outer[1] <= inner[1]
                                  and outer[2] >= inner[2] and outer[3] >= inner[3])


def camera_only_change(before, after):
    """The existing explicit invalidation key owns all non-camera dependencies."""
    return (before is not None and after is not None
            and before[:3] == after[:3] and before[6:] == after[6:])


class CanvasReconciler:
    """Replay a camera rebuild onto retained logical roles, preserving draw order.

    Restricted to synchronous camera-only rebuilds. Resetting layer registries
    remains safe: create calls return the retained IDs to the new registries.
    """
    kinds = ('image', 'polygon', 'line', 'oval', 'rectangle', 'text')

    def __init__(self, canvas, retained=()):
        self.canvas = canvas
        self.retained = set(retained)
        self.reused = self.created = self.removed = 0
        self.suppressed_clears = 0
        self.reused_tags = defaultdict(int)
        self.replay_by_kind=defaultdict(int);self.replay_ms=0.

    def __enter__(self):
        c = self.canvas
        self.originals = {name: getattr(c, name) for name in
                          ('delete','scale','move') + tuple('create_'+kind for kind in self.kinds)}
        self.instance_values = {name: c.__dict__.get(name) for name in self.originals}
        self.had_instance = {name: name in c.__dict__ for name in self.originals}
        self.old = set(c.find_all())
        self.available = defaultdict(deque)
        self.used = set(self.retained)
        for item in c.find_all():
            tags = tuple(c.gettags(item))
            if tags:
                self.available[(c.type(item), tags)].append(item)
        for kind in self.kinds:
            setattr(c, 'create_'+kind, self._creator(kind))
        c.delete = self._delete
        if self.retained:
            c.scale = lambda target,*args:self.originals['scale']('_camera_replay' if target=='all' else target,*args)
            c.move = lambda target,*args:self.originals['move']('_camera_replay' if target=='all' else target,*args)
        else:
            c.scale=self.originals['scale'];c.move=self.originals['move']
        return self

    def _creator(self, kind):
        def create(*coords, **options):
            from time import perf_counter
            started=perf_counter()
            self.replay_by_kind[kind]+=1
            tags = options.get('tags', ())
            if isinstance(tags, str):
                tags = self.canvas.tk.splitlist(tags)
            candidates = self.available.get((kind, tuple(tags)), ())
            while candidates and not self.canvas.type(candidates[0]):
                candidates.popleft()
            if candidates:
                item = candidates.popleft()
                self.canvas.coords(item, *coords)
                self.canvas.itemconfigure(item, **{'state': 'normal', **options})
                self.reused += 1
                for tag in tags:
                    self.reused_tags[tag] += 1
            else:
                item = self.originals['create_'+kind](*coords, **options)
                self.created += 1
            self.used.add(item)
            if self.retained:
                self.canvas.addtag_withtag('_camera_replay',item)
            # Match fresh Canvas creation order, including overlapping masks.
            self.canvas.tag_raise(item)
            self.replay_ms+=(perf_counter()-started)*1000
            return item
        return create

    def _delete(self, *targets):
        if targets == ('all',):
            self.suppressed_clears += 1
            # Unseen old roles must not affect bbox-based selection/layout queries
            # during replay. Reused roles are restored by their create calls.
            if self.retained:
                for item in self.old-self.retained:self.canvas.itemconfigure(item,state='hidden')
            else:
                self.canvas.itemconfigure('all', state='hidden')
            return
        self.originals['delete'](*targets)

    def __exit__(self, exc_type, exc, traceback):
        if self.retained:
            self.canvas.dtag('all','_camera_replay')
        for name in self.originals:
            if self.had_instance[name]:
                setattr(self.canvas, name, self.instance_values[name])
            else:
                delattr(self.canvas, name)
        if exc_type is None:
            stale = self.old-self.used
            for item in stale:
                self.originals['delete'](item)
            self.removed = len(stale)
        else:
            # An interrupted replay is not a valid published frame.
            self.originals['delete']('all')


def dirty_fill_provinces(dirty,painted,current):
    """Marker/army layout dirt must not evict unchanged offscreen fill images."""
    painted=painted or {};current=current or {}
    fields=('present','owner','controller','fill_color','occupation_color','mode')
    return {p for p in dirty if p not in painted or p not in current or any(
        getattr(painted[p],field)!=getattr(current[p],field) for field in fields)}


def dirty_location_provinces(dirty,painted,current):
    painted=painted or {};current=current or {}
    fields=('present','marker_color','owner_ring_color','label','capital_tags','selected','inspected','mode')
    return {p for p in dirty if p not in painted or p not in current or any(
        getattr(painted[p],field)!=getattr(current[p],field) for field in fields)}


class ProvinceRetention:
    """Keep interior province roles out of both Python emitters and Tk replay."""
    def __init__(self, canvas, roles, tiles, provinces, centers, before, after, dirty=(), tile_bounds=None, retain_all_fills=False, dirty_fills=None, retain_locations=False, dirty_locations=None):
        self.order = list(provinces)
        self.positions={p:i for i,p in enumerate(self.order)}
        self.provinces = {p for p in roles if p not in dirty and all(
            view[0]+20 <= centers(p)[0] <= view[2]-20 and
            view[1]+20 <= centers(p)[1] <= view[3]-20 for view in (before,after))}
        self.roles = {p:{role:list(ids) for role,ids in roles[p].items() if role!='inspection'}
                      for p in self.provinces}
        dirty_locations=dirty if dirty_locations is None else dirty_locations
        self.locations=({p for p in roles if p not in dirty_locations and roles[p].get('marker')}
                        if retain_locations else set(self.provinces))
        if retain_locations:
            for p in self.locations:
                self.roles.setdefault(p,{})
                for role in ('marker','owner_ring','label'):
                    if roles[p].get(role):self.roles[p][role]=list(roles[p][role])
        self.border_ids=set(canvas.find_withtag('province_raster_borders')) if retain_locations else set()
        self.country_border_ids=set(canvas.find_withtag('country_border')) if retain_locations else set()
        # Raster coverage is independent of marker visibility. A large province
        # crossing the viewport edge keeps its existing fill/occupation items even
        # when its marker must be reconciled. Camera-only changes do not alter its
        # pixels, and Canvas translation has already moved the retained items.
        fill_provinces=set(self.provinces)&tiles.keys()
        dirty_fills=dirty if dirty_fills is None else dirty_fills
        for p,bounds in (tile_bounds or {}).items():
            if p in tiles and p in roles and p not in dirty_fills and roles[p].get('fill') and (retain_all_fills or not (
                    bounds[2]<after[0] or bounds[0]>after[2] or bounds[3]<after[1] or bounds[1]>after[3])):
                fill_provinces.add(p)
                self.roles.setdefault(p,{})
                for role in ('fill','occupation'):
                    if roles[p].get(role):self.roles[p][role]=list(roles[p][role])
        self.tiles = {p:tiles[p] for p in fill_provinces}
        self.ids = {item for record in self.roles.values() for ids in record.values() for item in ids}
        self.ids.update(self.border_ids|self.country_border_ids)
        self.capitals = {p:list(canvas.find_withtag('capital_province_'+p)) for p in self.locations}
        self.ids.update(item for ids in self.capitals.values() for item in ids)
        self.canvas = canvas

    def place(self, province, role, ids, order=None):
        order = self.order if order is None else order
        index = self.positions[province] if order is self.order else order.index(province)
        for following in order[index+1:]:
            next_ids = (self.capitals.get(following,()) if role=='capital' else
                        self.roles.get(following,{}).get(role,()))
            if next_ids:
                for item in ids:self.canvas.tag_lower(item,next_ids[0])
                break


class IdlePrefetch:
    """At most four jobs, one per Tk callback; newer camera work cancels older."""
    def __init__(self, root, on_error=None):
        self.root = root
        self.on_error = on_error
        self.generation = 0
        self.handle = None
        self.completed = self.cancelled = 0

    def cancel(self):
        self.generation += 1
        if self.handle is not None:
            self.root.after_cancel(self.handle)
            self.cancelled += 1
            self.handle = None

    def schedule(self, jobs):
        self.cancel()
        generation = self.generation
        queue = deque(islice(jobs, 4))
        def step():
            if generation != self.generation:
                return
            self.handle = None
            try:
                queue.popleft()()
                self.completed += 1
            except Exception as error:
                if self.on_error:
                    self.on_error(error)
            if queue and generation == self.generation:
                self.handle = self.root.after(16, step)
        if queue:
            self.handle = self.root.after_idle(step)
