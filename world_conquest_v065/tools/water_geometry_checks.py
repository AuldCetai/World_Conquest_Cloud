"""Precision-bounded water/land overlay checks for offline authoring audits."""
def intersection_area(a,b):
    import shapely
    # GEOS floating overlay can return an impossible full input polygon when a
    # MultiPolygon contains near-zero coastal slits. The grid is 1000x finer
    # than display-outline precision and prevents that numerical failure.
    return shapely.intersection(a,b,grid_size=.000001).area

def material_parts(shape,minimum_area=.00000001):
    from tools.australia_testing import parts
    return [p for p in parts(shape) if p.area>minimum_area]
