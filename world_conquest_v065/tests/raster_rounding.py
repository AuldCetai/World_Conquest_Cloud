"""Independent coast proof using the existing v228 boundary-raster policy."""
from shapely.geometry import Point,box
from tools.us_states_v186 import geometry,U

def support_check(before,after,point,band):
    window=box(point.x-.01,point.y-.01,point.x+.01,point.y+.01)
    distances=[g.boundary.distance(point) for g in (before,after)]
    area=before.intersection(window).symmetric_difference(after.intersection(window)).area
    allowed=max(distances)<=band and abs(distances[0]-distances[1])<=1e-8 and area<=1e-8 and before.covers(point)==after.covers(point)
    return dict(cached_coast_distances=distances,local_support_area_error=area,raster_band=band,independently_verified_rounding=allowed)

def diagnostic(payloads,camera,pixels,subpixel_bits):
    result=[]
    for y,x in pixels:
        world=camera.unproject((float(x)+.5,float(y)+.5));point=Point(*world);supports=[]
        for payload in payloads:
            local=[]
            for rings in payload['land_raster_cache']['polygons'].values():
                if any(min(a for a,b in ring)-.02<=point.x<=max(a for a,b in ring)+.02 and min(b for a,b in ring)-.02<=point.y<=max(b for a,b in ring)+.02 for ring in rings):local.append(geometry(rings))
            supports.append(U(local))
        band=max(.001,.5/(2**subpixel_bits*camera.zoom))
        result.append(dict(pixel=[int(x),int(y)],world=world,**support_check(*supports,point,band)))
    return result
