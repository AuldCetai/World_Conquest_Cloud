"""Immutable derived triangles/topology. No zoom-dependent geometry or Tk state."""
from dataclasses import dataclass
from itertools import combinations
from math import floor
from types import MappingProxyType
import numpy as np
from .contracts import MapGeometry

@dataclass(frozen=True)
class PreparedGeometry:
    source: MapGeometry
    vertices: np.ndarray
    borders: np.ndarray
    bounds: np.ndarray
    cells: dict
    stats: dict
    all_vertices: np.ndarray
    def pick(self, point, known=None):
        """Exact authoritative parts; land wins water overlaps, later parts win ties."""
        x,y=point
        for i in sorted(self.query((x,y,x,y)),key=lambda i:(self.source.provinces[i].land,i),reverse=True):
            province=self.source.provinces[i]
            if known is not None and province.id not in known:continue
            if any(contains(point,ring) for ring in province.rings if len(ring)>=3):return province.id
        return None
    def query(self, view):
        a,b,c,d = view; found = set()
        for y in range(floor(b/128), floor(d/128)+1):
            for x in range(floor(a/128), floor(c/128)+1): found.update(self.cells.get((x,y), ()))
        return tuple(i for i in sorted(found) if self.bounds[i,0] <= c and self.bounds[i,2] >= a
                     and self.bounds[i,1] <= d and self.bounds[i,3] >= b)

def prepare(geometry):
    import mapbox_earcut
    from core.geometry_display import land_outline_segments
    vertices = []; water_vertices=[]; bounds = []; rings_count = 0; degenerate = 0
    for index,p in enumerate(geometry.provinces):
        points = [point for ring in p.rings for point in ring]
        bounds.append((min(x for x,y in points), min(y for x,y in points),
                       max(x for x,y in points), max(y for x,y in points)))
        # Existing format stores filled parts, not an exterior/hole nesting tree.
        # Triangulate every part independently, preserving its original coordinates.
        for ring in p.fill_rings if p.fill_rings is not None else p.rings:
            if len(ring) < 3: degenerate += 1; continue
            coordinates = np.asarray(ring, dtype=np.float64)
            indices = mapbox_earcut.triangulate_float64(coordinates, np.array([len(ring)], dtype=np.uint32))
            rings_count += 1
            if not len(indices): degenerate += 1; continue
            part = np.empty((len(indices), 3), dtype=np.float32)
            part[:,:2] = coordinates[indices]; part[:,2] = index
            (vertices if p.land else water_vertices).append(part)
    # Reuse validated, UI-independent shared-edge classification; no topology rewrite.
    lookup = {p.id:i for i,p in enumerate(geometry.provinces)}
    territories = {p.id:(*p.center,p.kind) for p in geometry.provinces}
    edges = {} if geometry.border_rows is not None else land_outline_segments({p.id:p.outlines if p.outlines is not None else p.rings for p in geometry.provinces}, territories,include_water=True)
    land={p.id for p in geometry.provinces if p.land}
    border_rows = [];micro_edges=0
    for (a,b), names in edges.items():
        land_names=[p for p in names if p in land]
        # Land precision slivers must not become round-cap dots. Keep short
        # water junction edges: deleting them can disconnect a longer chain.
        # Fill/picking geometry stays authoritative.
        length_squared=(a[0]-b[0])**2+(a[1]-b[1])**2
        if length_squared < 1e-14 or (land_names and length_squared < .01**2):
            micro_edges+=1
            continue
        if land_names:
            pairs=[(land_names[0],None)] if len(land_names)==1 else combinations(land_names,2)
        else:
            # No outside-frame strokes or internal polygon decomposition cuts.
            pairs=combinations(names,2)
        for left,right in pairs:
            border_rows.append((*a,*b,lookup[left],-1 if right is None else lookup[right]))
    triangles = np.concatenate(vertices) if vertices else np.empty((0,3), dtype=np.float32)
    all_vertices=np.concatenate([*water_vertices,triangles]) if water_vertices else triangles
    if geometry.border_rows is not None:
        borders=np.frombuffer(geometry.border_rows,dtype='<f4').reshape((-1,6));micro_edges=geometry.suppressed_micro_edges
        if not np.all(np.isfinite(borders)) or np.any(borders[:,4]<0) or np.any(borders[:,4]>=len(geometry.provinces)) or np.any(borders[:,5]<-1) or np.any(borders[:,5]>=len(geometry.provinces)):raise ValueError('Invalid precomputed border rows')
    else:borders = np.asarray(border_rows, dtype=np.float32).reshape((-1,6))
    bounds = np.asarray(bounds, dtype=np.float64).reshape((-1,4)); cells = {}
    for i,(a,b,c,d) in enumerate(bounds):
        for y in range(floor(b/128),floor(d/128)+1):
            for x in range(floor(a/128),floor(c/128)+1): cells.setdefault((x,y),[]).append(i)
    for array in (triangles,borders,bounds,all_vertices): array.flags.writeable = False
    stats = dict(provinces=len(bounds), land=sum(p.land for p in geometry.provinces),
                 rings=rings_count, degenerate_parts=degenerate, triangles=len(triangles)//3,
                 border_instances=len(borders),suppressed_micro_edges=micro_edges,all_triangles=len(all_vertices)//3,
                 array_bytes=triangles.nbytes+borders.nbytes+bounds.nbytes+(all_vertices.nbytes if all_vertices is not triangles else 0))
    return PreparedGeometry(geometry, triangles, borders, bounds,
                            MappingProxyType({k:tuple(v) for k,v in cells.items()}), MappingProxyType(stats),all_vertices)

def contains(point, ring):
    """Ray crossing with an explicit on-edge check; no nearest-centre fallback."""
    x,y=point;inside=False
    for a,b in zip(ring,(*ring[1:],ring[0])):
        ax,ay=a;bx,by=b
        cross=(x-ax)*(by-ay)-(y-ay)*(bx-ax)
        if abs(cross)<1e-9 and min(ax,bx)-1e-9<=x<=max(ax,bx)+1e-9 and min(ay,by)-1e-9<=y<=max(ay,by)+1e-9:return True
        if (ay>y)!=(by>y) and x<(bx-ax)*(y-ay)/(by-ay)+ax:inside=not inside
    return inside
