"""Shared offline water normalization/hash helpers; requires Shapely for geometry.
The obsolete all-campaign generator has been retired to protect frozen maps.
"""
import hashlib
import json


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def coast_land(shapes, gap_tolerance=0.0, minimum_hole_area=1.0):
    """Close subpixel interior seams for offshore calculations only."""
    from shapely import set_precision
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    merged=set_precision(unary_union(shapes),0)
    if gap_tolerance:
        # Close tiny cracks without removing any original land or real islands.
        merged=unary_union([merged,merged.buffer(gap_tolerance,quad_segs=2).buffer(-gap_tolerance,quad_segs=2)])
    polygons=[merged] if merged.geom_type=='Polygon' else list(merged.geoms)
    return unary_union([Polygon(p.exterior,[ring for ring in p.interiors if Polygon(ring).area>=minimum_hole_area]) for p in polygons if p.geom_type=='Polygon'])


if __name__=='__main__':
    raise SystemExit('The v110 all-campaign coastal generator is retired. Use tools/build_water_locations.py; frozen maps must remain unchanged.')
