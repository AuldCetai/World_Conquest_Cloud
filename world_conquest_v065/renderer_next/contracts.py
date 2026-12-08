"""Read-only boundary between the simulation and a renderer."""
from dataclasses import dataclass, replace, field
from math import isfinite
from types import MappingProxyType
from typing import Callable, Mapping, Protocol

SCALES = (1.5, 2., 2.5, 3., 3.75, 4.5, 6., 7.5, 9., 10., 12.)
Color = tuple[float, float, float, float]

@dataclass(frozen=True)
class Province:
    id: str
    kind: str
    rings: tuple
    center: tuple[float, float]
    outlines: tuple | None = None
    fill_rings: tuple | None = None
    label_eligible: bool = True
    def __post_init__(self):
        rings=tuple(tuple(tuple(point) for point in ring) for ring in self.rings)
        center=tuple(self.center)
        if not self.id or len(center)!=2 or any(not isfinite(v) for v in center):
            raise ValueError('Invalid province identity/center')
        if any(len(point)!=2 or any(not isfinite(v) for v in point) for ring in rings for point in ring):
            raise ValueError('Nonfinite/invalid polygon coordinate')
        object.__setattr__(self,'rings',rings);object.__setattr__(self,'center',center)
        if self.outlines is not None:
            outlines=tuple(tuple(tuple(point) for point in ring) for ring in self.outlines)
            if any(len(point)!=2 or any(not isfinite(v) for v in point) for ring in outlines for point in ring):raise ValueError('Invalid display outline')
            object.__setattr__(self,'outlines',outlines)
        if self.fill_rings is not None:
            fills=tuple(tuple(tuple(point) for point in ring) for ring in self.fill_rings)
            if not any(len(ring)>=3 for ring in fills) or any(len(point)!=2 or any(not isfinite(v) for v in point) for ring in fills for point in ring):raise ValueError('Invalid raster fill coordinate')
            object.__setattr__(self,'fill_rings',fills)
    @property
    def land(self): return self.kind not in ('Sea Zone', 'Ocean')

@dataclass(frozen=True)
class MapGeometry:
    map_id: str
    size: tuple[int, int]
    revision: str
    provinces: tuple[Province, ...]
    border_rows: bytes | None = None
    suppressed_micro_edges: int = 0
    def __post_init__(self):
        object.__setattr__(self,'size',tuple(self.size))
        object.__setattr__(self,'provinces',tuple(self.provinces))
        if len(self.size)!=2 or any(type(v) is not int or v<=0 for v in self.size):
            raise ValueError('Invalid map dimensions')
        if not self.provinces or len({p.id for p in self.provinces})!=len(self.provinces):
            raise ValueError('Empty/duplicate province geometry')

@dataclass(frozen=True)
class Appearance:
    owner: str
    controller: str
    color: Color
    controller_color: Color
    def __post_init__(self):
        if not isinstance(self.owner,str) or not self.owner or not isinstance(self.controller,str) or not self.controller:
            raise ValueError('Owner/controller must be nonempty tags')
        object.__setattr__(self,'color',tuple(self.color))
        object.__setattr__(self,'controller_color',tuple(self.controller_color))
        for color in (self.color, self.controller_color):
            if len(color) != 4 or any(not isfinite(v) or not 0 <= v <= 1 for v in color):
                raise ValueError('Colors must contain four finite values in [0,1]')

@dataclass(frozen=True)
class Snapshot:
    geometry_revision: str
    revision: int
    appearances: Mapping[str, Appearance]
    visibility: Mapping[str, int] = field(default_factory=dict)
    overlays: tuple = ()
    options: Mapping[str,bool | str] = field(default_factory=dict)
    bindings: Mapping[str,str] = field(default_factory=dict)
    inspected: str | None = None
    country_names: Mapping[str,str] = field(default_factory=dict)
    label_scale: float = 1.
    geographic_labels: Mapping = field(default_factory=dict)
    def __post_init__(self):
        if type(self.revision) is not int or self.revision<0:raise ValueError('Invalid snapshot revision')
        object.__setattr__(self, 'appearances', MappingProxyType(dict(self.appearances)))
        visibility=dict(self.visibility)
        if visibility and (visibility.keys()!=self.appearances.keys() or any(type(v) is not int or v not in (0,1,2) for v in visibility.values())):
            raise ValueError('Visibility must cover every province with unknown/fog/visible (0/1/2)')
        object.__setattr__(self,'visibility',MappingProxyType(visibility))
        object.__setattr__(self,'overlays',tuple(self.overlays))
        if set(self.options)-{'borders','country_labels','graphics_profile','visual_relief'} or any(type(v) is not bool for k,v in self.options.items() if k!='graphics_profile') or self.options.get('graphics_profile','Office') not in ('Office','Detail','Flat'):raise ValueError('Invalid presentation option')
        object.__setattr__(self,'options',MappingProxyType(dict(self.options)))
        names=dict(self.country_names)
        if any(not isinstance(k,str) or not isinstance(v,str) or not v.strip() or len(v)>80 for k,v in names.items()):raise ValueError('Invalid country short names')
        if self.label_scale not in (.75,1.,1.25):raise ValueError('Invalid country label scale')
        object.__setattr__(self,'country_names',MappingProxyType(names))
        groups={}
        for key,value in self.geographic_labels.items():
            if not isinstance(key,str) or not key or len(value)!=2:raise ValueError('Invalid geographic label group')
            text,ids=value;ids=tuple(ids)
            if not isinstance(text,str) or not text.strip() or len(text)>80 or not ids or len(set(ids))!=len(ids) or any(p not in self.appearances for p in ids):raise ValueError('Invalid geographic label members/name')
            groups[key]=(text,ids)
        object.__setattr__(self,'geographic_labels',MappingProxyType(groups))
        from core.input_bindings import validate
        object.__setattr__(self,'bindings',MappingProxyType(validate(self.bindings) if self.bindings else {}))
        if self.inspected is not None and self.inspected not in self.appearances:raise ValueError('Unknown inspected province')
        if len({o.id for o in self.overlays})!=len(self.overlays):raise ValueError('Duplicate overlay ID')
        if any(o.province not in self.appearances for o in self.overlays):raise ValueError('Unknown overlay province')
    def updated(self, changes):
        if set(changes) - self.appearances.keys(): raise ValueError('Unknown province')
        return replace(self, revision=self.revision + 1,
                       appearances={**self.appearances, **changes})

@dataclass(frozen=True)
class Overlay:
    id: str
    kind: str
    province: str
    point: tuple[float,float]
    end: tuple[float,float] = (0.,0.)
    text: str = ''
    asset: str = ''
    color: Color = (1.,1.,1.,1.)
    offset: tuple[float,float] = (0.,0.)
    army_ids: tuple[str,...] = ()
    layer: int = 10
    points: tuple = ()
    moving: bool = False
    background: Color = (1.,1.,1.,1.)
    def __post_init__(self):
        if type(self.moving) is not bool:raise ValueError('Invalid movement role')
        points=tuple(tuple(p) for p in self.points)
        if len(points)>4096 or any(len(p)!=2 or any(not isfinite(v) for v in p) for p in points):raise ValueError('Invalid route path')
        if points and (self.kind!='route' or len(points)<2):raise ValueError('Path is only valid on a route')
        object.__setattr__(self,'points',points)
        for name in ('point','end','offset'):
            values=tuple(getattr(self,name))
            if len(values)!=2 or any(not isfinite(v) for v in values):raise ValueError('Invalid overlay coordinates')
            object.__setattr__(self,name,values)
        object.__setattr__(self,'army_ids',tuple(self.army_ids))
        object.__setattr__(self,'color',tuple(self.color))
        object.__setattr__(self,'background',tuple(self.background))
        if len(self.background)!=4 or any(not isfinite(v) or not 0<=v<=1 for v in self.background):raise ValueError('Invalid overlay background')
        if not self.id or self.kind not in ('location','capital','label','army','flag','route','connection','arrow','battle','contact','siege','fort','selection','good'):
            raise ValueError('Invalid overlay identity/kind')
        if self.layer<0 and self.kind!='connection':raise ValueError('Only geographic connections may render below fog')
        if len(self.color)!=4 or any(not isfinite(v) or not 0<=v<=1 for v in self.color):raise ValueError('Invalid overlay color')

@dataclass(frozen=True)
class Camera:
    zoom: float = 3.
    pan: tuple[float, float] = (0., 0.)
    def __post_init__(self):
        object.__setattr__(self,'pan',tuple(self.pan))
        if self.zoom not in SCALES or len(self.pan)!=2 or any(not isfinite(v) for v in self.pan):
            raise ValueError('Invalid camera')
    def project(self, point):
        return tuple(point[i] * self.zoom + self.pan[i] for i in (0, 1))
    def unproject(self, point):
        return tuple((point[i] - self.pan[i]) / self.zoom for i in (0, 1))
    def centered(self, point, viewport):
        return replace(self, pan=tuple(viewport[i] / 2 - point[i] * self.zoom for i in (0, 1)))
    def moved(self, dx, dy):
        return replace(self, pan=(self.pan[0] + dx, self.pan[1] + dy))
    def zoomed(self, zoom, anchor):
        world = self.unproject(anchor)
        return Camera(zoom, tuple(anchor[i] - world[i] * zoom for i in (0, 1)))
    def view(self, viewport):
        return (*self.unproject((0, 0)), *self.unproject(viewport))

@dataclass(frozen=True)
class InputEvent:
    kind: str
    position: tuple[float, float]
    modifiers: int = 0

class Renderer(Protocol):
    def update(self, changes: Mapping[str, Appearance]) -> None: ...
    def draw(self, camera: Camera, viewport: tuple[int, int]) -> None: ...
    def close(self) -> None: ...

EventSink = Callable[[InputEvent], None]
