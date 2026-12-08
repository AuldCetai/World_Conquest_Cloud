"""Independent GPU ID-transition versus actual border-contrast audit."""
import base64,gc,json,sys,zipfile,zlib
from pathlib import Path
from dataclasses import replace
import numpy as np,moderngl
from PIL import Image,ImageFilter
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.source import load_map
from renderer_next.contracts import Province,MapGeometry,Snapshot,Appearance,Camera
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from water_pixels_v162 import ids
from tools.australia_testing import geometry_tools
P,_,U=geometry_tools()
from shapely.geometry import LineString
from tools.geographic_borders_v166 import parts_lines

class Background:
    def tiles(self,*args):return ()


def water_rows(g,prepared):
    water=np.array([not p.land for p in g.provinces]);a=prepared.borders
    return a[(a[:,5]>=0)&water[a[:,4].astype(int)]&water[np.maximum(0,a[:,5].astype(int))]]


def audit(renderer,ctx,target,scene,camera,land):
    renderer.set_snapshot(replace(scene,options={'borders':False}));renderer.draw(camera,(800,600));ctx.finish()
    raster=ids(renderer,800,600)
    plain=np.frombuffer(target.read(components=3),dtype='u1').reshape(600,800,3)[::-1].copy()
    renderer.set_snapshot(replace(scene,options={'borders':True}));renderer.draw(camera,(800,600));ctx.finish()
    bordered=np.frombuffer(target.read(components=3),dtype='u1').reshape(600,800,3)[::-1].copy()
    contrast=(np.max(np.abs(bordered.astype(int)-plain.astype(int)),axis=2)>2).astype('uint8')*255
    near=np.asarray(Image.fromarray(contrast).filter(ImageFilter.MaxFilter(5)))>0
    water=(raster>=0)&~land[np.maximum(0,raster)]
    edges=np.zeros_like(water)
    edges[:,:-1] |= water[:,:-1]&water[:,1:]&(raster[:,:-1]!=raster[:,1:])
    edges[:-1] |= water[:-1]&water[1:]&(raster[:-1]!=raster[1:])
    edges[:3]=False;edges[-3:]=False;edges[:,:3]=False;edges[:,-3:]=False
    missing=edges&~near
    return raster,int(edges.sum()),np.argwhere(missing),bordered


def barrier_probe(renderer,ctx,target,scene,prepared,change,map_id,release):
    names=[p.id for p in prepared.source.provinces]
    # Authoritative filled rings, not the derived stroke cache, locate the probe.
    provinces={p.id:p for p in prepared.source.provinces}
    a,b=change['provinces']
    shared=U([P(r).buffer(0) for r in provinces[a].rings]).boundary.intersection(U([P(r).buffer(0) for r in provinces[b].rings]).boundary)
    line=max(parts_lines(shared),key=lambda l:l.length)
    centre=tuple(line.interpolate(.5,normalized=True).coords[0]);expected={names.index(a),names.index(b)}
    for zoom in (1.5,10.):
        camera=Camera(zoom).centered(centre,(800,600))
        renderer.set_snapshot(replace(scene,options={'borders':False}));renderer.draw(camera,(800,600));ctx.finish()
        raster=ids(renderer,800,600)
        self_ids=set(raster[297:304,397:404].ravel())
        assert expected<=self_ids,(map_id,change['feature'],zoom,'barrier ID join')
        plain=np.frombuffer(target.read(components=3),dtype='u1').reshape(600,800,3)[::-1].copy()
        renderer.set_snapshot(replace(scene,options={'borders':True}));renderer.draw(camera,(800,600));ctx.finish()
        bordered=np.frombuffer(target.read(components=3),dtype='u1').reshape(600,800,3)[::-1].copy()
        assert np.any(np.abs(bordered[297:304,397:404].astype(int)-plain[297:304,397:404].astype(int))>2),(map_id,change['feature'],zoom,'missing barrier border')
        if zoom==10.:Image.fromarray(bordered).save(ROOT/f'validation_current/barrier_{release}_{map_id}_{change["kind"].replace(" ","_")}.png')
    return 2


def main(release='v166',baseline_release='v165'):
    ctx=moderngl.create_standalone_context(require=330);target=ctx.simple_framebuffer((800,600),components=4);results=[]
    try:
        with zipfile.ZipFile(ROOT.parent/f'World_Conquest_{baseline_release}.zip') as archive:
            for m in ('world_1400','world_1401_1350','japan_1400','north_america'):
                current,_,_=load_map(m)
                raw=json.loads(archive.read(f'World_Conquest_{baseline_release}/maps/{m}/province_polygons.json'))
                old=MapGeometry(m,current.size,'before',tuple(replace(p,rings=raw['polygons'][p.id]) for p in current.provinces),zlib.decompress(base64.b64decode(raw['render_borders']['data'])))
                oldp=prepare(old);newp=prepare(current)
                oldwater=water_rows(old,oldp);newwater=water_rows(current,newp)
                oldlines=U([LineString([r[:2],r[2:4]]) for r in oldwater])
                expected=U([LineString([r[:2],r[2:4]]) for r in newwater])
                added=expected.difference(oldlines.buffer(.004))
                gaps=sorted((g for g in parts_lines(added) if not g.is_empty and g.length>1e-6),key=lambda l:-l.length)
                views=[tuple(g.interpolate(.5,normalized=True).coords[0]) for g in gaps[:2]]
                for row in sorted(newwater,key=lambda r:-np.linalg.norm(r[:2]-r[2:4])):
                    if len(views)>=3:break
                    views.append(tuple((row[:2]+row[2:4])/2))
                arrays={};captures={};counts={};checks=0;samples=0;barriers=0
                for label,g,prepared in [('before',old,oldp),('after',current,newp)]:
                    arrays[label]=prepared.stats['array_bytes'];land=np.array([p.land for p in g.provinces])
                    appearance={p.id:Appearance('same','same',(.4,.35,.25,1) if p.land else (.08,.14,.19,1),(.4,.35,.25,1) if p.land else (.08,.14,.19,1)) for p in g.provinces}
                    scene=Snapshot(g.revision,0,appearance,dict.fromkeys(appearance,2),(),{})
                    renderer=GLRenderer(ctx,prepared,scene,Background(),target=target);missing_total=0
                    try:
                        for i,centre in enumerate(views):
                            for zoom in (1.5,10.):
                                camera=Camera(zoom).centered(centre,(800,600))
                                raster,n,missing,rgb=audit(renderer,ctx,target,scene,camera,land)
                                missing_total+=len(missing)
                                key=(i,zoom)
                                if label=='before':captures[key]=(raster>=0,(raster>=0)&land[np.maximum(0,raster)])
                                else:
                                    self_land=(raster>=0)&land[np.maximum(0,raster)]
                                    assert np.array_equal(self_land,captures[key][1]),(m,key,'coast pixels changed')
                                    assert not np.any((raster<0)&captures[key][0]),(m,key,'new fill gap')
                                    if len(missing):
                                        (ROOT/f'validation_current/water_stroke_failure_{release}.json').write_text(json.dumps(dict(map=m,view=centre,zoom=zoom,missing=missing[:30].tolist())))
                                    assert not len(missing),(m,key,'missing water stroke',len(missing))
                                    checks+=1;samples+=n
                                if zoom==10.:Image.fromarray(rgb).save(ROOT/f'validation_current/water_{release}_{m}_{label}_{i}.png')
                        if label=='after':
                            fog=replace(scene,visibility=dict.fromkeys(appearance,1))
                            _,n,missing,_=audit(renderer,ctx,target,fog,Camera(10.).centered(views[0],(800,600)),land)
                            assert not len(missing),(m,'FoW stroke gap',len(missing));checks+=1;samples+=n
                            if release=='v167':
                                changes=json.loads((ROOT/f'validation_current/geographic_borders_{release}.json').read_text(encoding='utf-8'))[m]['changes']
                                chosen={c['kind']:c for c in changes}
                                for change in chosen.values():barriers+=barrier_probe(renderer,ctx,target,scene,prepared,change,m,release)
                    finally:renderer.close()
                    counts[label]=missing_total
                result=dict(map=m,views=checks,barrier_views=barriers,water_transition_samples=samples,missing_before=counts['before'],missing_after=counts['after'],restored_line_length=added.length,array_bytes_before=arrays['before'],array_bytes_after=arrays['after'],no_new_fill_gaps=True,coast_pixels_exact=True)
                results.append(result);print(json.dumps(result),flush=True)
                del current,old,oldp,newp,prepared;gc.collect()
        (ROOT/f'validation_current/geographic_pixels_{release}.json').write_text(json.dumps(dict(passed=True,device=ctx.info['GL_RENDERER'],maps=results,manual_gui_tested=False),indent=2))
    finally:target.release();ctx.release()

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--release',choices=('v166','v167'),default='v166')
    args=parser.parse_args();main(args.release,'v166' if args.release=='v167' else 'v165')
