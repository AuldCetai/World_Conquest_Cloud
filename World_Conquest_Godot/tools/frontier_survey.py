"""Bake four administrative charts and the surrounding uncharted land.
Input cache: Natural Earth 10m admin0, rivers, lakes and Terrarium PNGs.
The base survey is immutable. New contours end on its registered edges.
"""
import json, sys, math, zlib, hashlib, collections
from pathlib import Path
import numpy as np
import shapely as g
from shapely.geometry import shape
from scipy.spatial import cKDTree
from scipy.ndimage import map_coordinates, gaussian_filter
from PIL import Image
from ming_survey import HERE, project, unproject, save, read

ROOT=HERE/'data/regions'
OUT=ROOT/'frontier'
DEST=HERE/'data/scenarios/japan_1400'
FRAME=[-7600,-5580,18500,11990]
GROUPS=['north','philippines','vietnam','taiwan']
NAMES=['Siberia & Steppe','Philippines','Vietnam','Taiwan']
def digest(file): return hashlib.sha256(file.read_bytes()).hexdigest()
def polygons(a,min_area=0):
    return [p for p in g.get_parts(a) if p.geom_type=='Polygon' and p.area>min_area]
def broad(a,area=0):
    return g.union_all([g.Polygon(p.exterior) for p in polygons(g.make_valid(a),area)])
def clipped(a,box):
    return g.intersection(g.make_valid(a),box)
def triangles(a):
    t=g.constrained_delaunay_triangles(a)
    assert abs(t.area-a.area)<.1
    return g.get_coordinates(t).reshape(-1,4,2)[:,:3].reshape(-1,2).round(4).tolist()

def island_rivers(land):
    """Schematic Taiwanese drainage where 1:10m global river lines stop."""
    courses=[
        ('Tamsui',[(121.36,24.64),(121.30,24.79),(121.40,24.94),(121.49,25.03),(121.46,25.13),(121.37,25.23)]),
        ('Dajia',[(121.32,24.34),(121.06,24.25),(120.84,24.17),(120.80,24.27),(120.63,24.31),(120.50,24.37)]),
        ('Zhuoshui',[(121.20,24.05),(121.13,23.89),(120.96,23.79),(120.70,23.79),(120.57,23.81),(120.39,23.82),(120.12,23.86)]),
        ('Zengwen',[(120.70,23.45),(120.54,23.30),(120.47,23.12),(120.30,23.13),(120.04,23.04)]),
        ('Gaoping',[(120.85,23.36),(120.68,23.10),(120.65,22.94),(120.48,22.84),(120.42,22.59),(120.43,22.42)]),
        ('Hualien',[(121.31,23.72),(121.45,23.73),(121.55,23.91),(121.69,23.96)]),
        ('Xiuguluan',[(121.19,23.13),(121.32,23.36),(121.36,23.49),(121.48,23.51),(121.54,23.47),(121.60,23.45)]),
        ('Beinan',[(121.07,23.17),(121.17,23.06),(121.13,22.86),(121.21,22.77)]),
        ('Lanyang',[(121.44,24.39),(121.52,24.59),(121.71,24.71),(121.89,24.69)])]
    from scipy.interpolate import CubicSpline
    out=[]
    for name,waypoints in courses:
        path=project(waypoints)
        dist=np.r_[0,np.cumsum(np.linalg.norm(np.diff(path,axis=0),axis=1))]
        t=np.linspace(0,dist[-1],round(dist[-1]*1.3))
        spline=CubicSpline(dist,path)
        q=spline(t);tangent=spline(t,1)
        bend=np.sin(t*.12)+np.sin(t*.268)*.4+np.sin(t*.473)*.18
        q+=bend[:,None]*np.column_stack([-tangent[:,1],tangent[:,0]])
        p=max(g.get_parts(g.LineString(q).intersection(land)),key=lambda a:a.length)
        out.append(dict(name=name,width=1.08 if name in ('Zhuoshui','Gaoping','Tamsui') else .72,points=g.get_coordinates(p).round(3).tolist()))
    return out

def survey(cache):
    # Wrap the date line within Asia. No North American territory is playable.
    left,top,w,h=FRAME
    frame=g.box(left,top,left+w,top+h)
    window=g.box(*np.r_[unproject([left,top+h]),unproject([left+w,top])])
    def wrap(p):
        a,b,c,d=p.bounds
        if c<0:p=g.transform(p,lambda pts:pts+[360,0])
        return g.transform(p.intersection(window),project)
    nations={}
    for f in read(cache/'countries.geojson')['features']:
        code=f['properties']['ADM0_A3']
        parts=[wrap(p) for p in polygons(shape(f['geometry'])) if p.bounds[2]>80 or p.bounds[0]<-165]
        if parts:nations[code]=broad(g.union_all(parts),1.3)
    korea=read(ROOT/'korea/geometry.json')['polygons']
    pen=g.union_all([g.Polygon(r) for rings in korea.values() for r in rings])
    ming=g.transform(shape(read(ROOT/'ming/terrain_coast.geojson')),project)
    past=g.set_precision(g.union_all([ming,pen]),.0001)
    # Taper to the Altai in the southwest, and follow the Hexi frontier to
    # Liaodong. Use only the northeastern side of this line.
    line=[(87,84),(87.2,75),(88.5,72),(87.4,68),(88.1,62),(86.9,57),(87.7,53),(87.2,51),
        (85.9,48.2),(85.1,46.6),(86.1,44.1),(87.7,43.2),(89.1,42.3),(91.8,42.6),(93,41.1),(94.2,39.92),(96,39.75),(98.4,39.7),
        (106,35),(118,36.3),(121,39.4),(124,40.3),(128.7,41.4),(130.5,41.8),(140,43.6),
        (143,44.5),(147,42.7),(156,46),(170,58),(190.6,61),(192,80)]
    front=g.Polygon(project(line))
    source=g.union_all([nations[k] for k in ['RUS','CHN','MNG']])
    north=source.intersection(front)
    # Remove the peninsula and the whole Chinese survey, including irregular
    # inland boundaries. Never stamp an interpreted coast on top of them.
    def prepare(a,threshold,tol):
        a=g.set_precision(broad(a,threshold).simplify(tol),.0001)
        return g.set_precision(broad(a.difference(past),threshold).difference(past),.0001)
    zones=[prepare(north,16,.91),prepare(nations['PHL'],2,.22),prepare(nations['VNM'],3,.26)]
    taiwan=nations['TWN'].intersection(g.box(*np.r_[project([119,26]),project([123,21])]))
    zones.append(prepare(taiwan,2,.19))
    for i,land in enumerate(zones):
        print(GROUPS[i],land.bounds,int(land.area),len(polygons(land)),len(g.get_coordinates(land)),flush=True)
        assert not land.is_empty and frame.covers(land)
    known=g.union_all(zones)
    # Missing countries stay an opaque silhouette, including Borneo,
    # Laos, Cambodia, and the far side of the Bering Strait.
    shade=g.union_all([a for k,a in nations.items() if k not in ('JPN','PRK','KOR','VNM','PHL','HKG','MAC','MNG')])
    shade=g.difference(g.set_precision(shade,.0001),g.union_all([past,known]))
    shade=g.union_all([p.simplify(.65) for p in polygons(shade,6)]).difference(g.union_all([known,past]))
    shade=g.union_all(polygons(shade,3))
    (OUT/'uncharted.wkbz').write_bytes(zlib.compress(g.to_wkb(shade),9))
    # Coast classification ignores the administrative edges.
    landmass=g.union_all([past,known,shade,nations['KOR'],nations['PRK']])
    sea=landmass.buffer(.95).buffer(-.95).boundary.simplify(.7)
    streams=[];lakes=[]
    g.prepare(known)
    for water,kind in [('rivers','river'),('lakes','lake')]:
        for f in read(cache/(water+'.geojson'))['features']:
            geo=shape(f['geometry'])
            props=f['properties']
            if geo.bounds[2]<84 or geo.bounds[3]<3:continue
            for part in g.get_parts(geo):
                if part.bounds[2]<84 or part.bounds[3]<3:continue
                piece=wrap(part)
                if not g.intersects(known,piece): continue
                rank=int(props.get('scalerank') or 6)
                for q in g.get_parts(g.intersection(piece,known)):
                    if kind=='river' and q.geom_type=='LineString' and q.length>8:
                        streams.append(dict(name=props.get('name_en') or props.get('name') or '',width=round(max(.45,3.8-.43*rank),2),points=g.get_coordinates(q.simplify(.38)).round(3).tolist()))
                    if kind=='lake' and q.geom_type=='Polygon' and q.area>50:
                        lake=q.simplify(.4)
                        lakes.append(dict(name=props.get('name') or '',triangles=triangles(lake),rings=[np.asarray(r.coords).round(3).tolist() for r in [lake.exterior,*lake.interiors]]))
    streams.extend(island_rivers(zones[3]))
    print('streams/lakes',len(streams),len(lakes),flush=True)
    save(OUT/'water.json',dict(rivers=streams,lakes=lakes))
    for label,geom in zip(GROUPS+['shore'],zones+[sea]):
        (OUT/(label+'.wkbz')).write_bytes(zlib.compress(g.to_wkb(geom),9))

def feature(name):
    return g.from_wkb(zlib.decompress((OUT/(name+'.wkbz')).read_bytes()))

class Elevation:
    def __init__(self,cache):
        self.data={}
        for z,west,east,north,south in [(6,47,65,10,24),(7,100,109,53,62)]:
            plan=np.zeros((south-north+1,256,east-west+1,256),dtype='float32')
            for x in range(west,east+1):
                for y in range(north,south+1):
                    file=cache/'dem'/f'{z}-{x%(2**z)}-{y}.png'
                    if file.exists():
                        tile=np.asarray(Image.open(file).convert('RGB'),np.float32)
                        plan[y-north,:,x-west,:]=np.maximum(0,tile[:,:,0]*256+tile[:,:,1]+tile[:,:,2]/256-32768)
            self.data[z]=(west,north,plan.reshape((-1,(east-west+1)*256)))
    def height(self,xy,z):
        x0,y0,table=self.data[z]
        lon,lat=unproject(xy).T
        ix=((lon+180)/360*2**z-x0)*256-.5
        iy=((1-np.arcsinh(np.tan(np.deg2rad(lat)))/np.pi)*2**(z-1)-y0)*256-.5
        return map_coordinates(table,[iy,ix],order=1,mode='nearest')
    
def relief(cache):
    dem=Elevation(cache)
    for i,key in enumerate(GROUPS):
        land=feature(key)
        x0,y0,x1,y1=land.bounds
        scale=4.5 if not i else 1.5
        size=np.ceil([(x1-x0+36)/scale,(y1-y0+36)/scale]).astype(int)
        x,y=np.arange(size[0])*scale+x0-18,np.arange(size[1])*scale+y0-18
        height=np.empty(size[::-1],np.float32)
        for k in range(0,len(y),96):
            coords=np.stack(np.meshgrid(x,y[k:k+96]),axis=-1)
            height[k:k+96]=dem.height(coords.reshape(-1,2),6 if i==0 else 7).reshape(coords.shape[:2])
        # Each chart has continuous height, directional relief and roughness.
        soft=gaussian_filter(height,1.1)
        dy,dx=np.gradient(soft)
        sun=np.tanh((dy+dx)*.007)
        ridge=np.hypot(dy,dx)
        tex=np.dstack((np.sqrt(soft/4500)*255,127.5+127*sun,np.sqrt(ridge/170)*255))
        Image.fromarray(np.uint8(tex.clip(0,255))).save((Path(__file__).resolve().parents[1]/'Assets/terrain/frontier_sources')/(key+'_relief.png'),optimize=True)
        print(key,'relief',size,round(height.max()))
if __name__=='__main__':
    cache=Path(sys.argv[1])
    survey(cache)
    relief(cache)
