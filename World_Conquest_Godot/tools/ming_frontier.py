"""Early Ming survey envelope, offline extraction from Natural Earth Admin 0 at 1:10m.
Coordinates in longitude, latitude. The inland line approximates the administered
core and frontier commands c. 1400, not distant tributaries or later conquests.
Run in a staging directory with countries.geojson from the Korean survey.
"""
import json, math, random, sys
from pathlib import Path
import shapely as g
from shapely.geometry import shape, mapping
# From Jiayu Pass past the Hexi garrisons and northern commands to Liaodong.
# The sea and southern edge are clipped to geographical land below.
FRONTIER = [
 (98.18,39.86),(98.47,40.18),(99.49,40.06),(100.42,39.77),(101.37,39.30),
 (102.13,38.94),(102.78,38.40),(103.42,37.78),(104.50,37.42),
 (105.49,38.16),(105.98,39.20),(106.54,39.72),(106.93,40.27),
 (108.54,40.61),(109.86,40.69),(110.72,40.38),(111.54,40.39),
 (112.73,40.78),(113.65,41.01),(114.88,41.33),(115.67,42.33),
 (116.35,42.71),(117.24,42.07),(118.29,41.91),(118.91,41.85),
 (119.47,41.41),(120.11,41.18),(121.13,41.62),(122.51,42.09),
 (123.91,42.92),(124.48,42.59),(124.45,41.87),(124.96,41.32),
 (125.32,40.48),(124.56,39.89),(123.32,39.27),(122.66,38.33),
 (123.36,37.04),(123.01,30.01),(119.82,24.33),(114.06,20.23),
 (111.41,17.57),(106.45,17.78),(106.59,21.08),(102.74,21.15),
 (101.75,21.01),(100.06,21.31),(98.65,22.64),(97.83,24.51),
 (98.42,25.82),(99.02,26.50),(99.33,27.28),(99.65,27.72),
 (100.18,28.10),(100.84,28.35),(101.52,29.52),(101.91,30.25),
 (102.21,31.17),(103.17,32.89),(103.96,33.38),(103.50,34.41),
 (102.68,35.22),(101.95,35.81),(101.22,36.03),(100.74,36.73),
 (101.59,37.46),(101.95,37.91),(101.10,38.25),(100.12,38.49),
 (99.43,38.97),(98.76,39.07),(98.25,39.39)]
def outline(path):
    rng = random.Random(1400)
    def refine(a,b):
        dx,dy=b[0]-a[0],b[1]-a[1]
        if math.hypot(dx,dy)<.04: return [a]
        t=rng.uniform(-.135,.135)
        p=((a[0]+b[0])/2-dy*t,(a[1]+b[1])/2+dx*t)
        return refine(a,p)+refine(p,b)
    edge=g.Polygon([v for a,b in zip(FRONTIER,FRONTIER[1:]+FRONTIER[:1]) for v in refine(a,b)])
    countries=json.loads(Path(path).read_text('utf8'))['features']
    coast=g.union_all([shape(f['geometry']) for f in countries if f['properties']['ADM0_A3'] in ('CHN','HKG','MAC')])
    body=coast.intersection(edge)
    parts=[g.Polygon(p.exterior) for p in g.get_parts(body) if p.area>.00033]
    return g.union_all(parts)
if __name__=='__main__':
    land=outline(sys.argv[1])
    print(land.bounds,land.area,len(g.get_parts(land)),land.is_valid)
    Path('land.geojson').write_text(json.dumps(mapping(land),separators=(',',':')),'utf8')
