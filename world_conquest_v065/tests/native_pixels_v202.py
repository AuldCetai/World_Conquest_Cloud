"""Opt-in exact paired GPU masks and changed-border picking for v202."""
import argparse
import ctypes
from dataclasses import replace
import gc
import json
from pathlib import Path
import sys
import time
import zipfile
import moderngl
import numpy as np
from PIL import Image

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT));sys.path.insert(0,str(ROOT/'tests'))
from shapely.geometry import Polygon
from shapely import union_all as U
def shape_for(rings):return U([Polygon(r) for r in rings if len(r)>=3])
STAGE=ROOT/'validation_current/france_germany_v202_candidate'
from tests.map_render_probe import geometry,rows
from renderer_next.contracts import Appearance,Snapshot,Camera
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer
from geographic_pixels_v166 import audit,Background


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--candidate',action='store_true');parser.add_argument('--only-view',type=int);parser.add_argument('--timing-only',action='store_true');parser.add_argument('--map',default='world_1400');args=parser.parse_args()
    m=args.map;base=STAGE if args.candidate else ROOT
    report=json.loads(((STAGE/'report.json')if args.candidate else ROOT/'validation_current/france_germany_v202.json').read_text(encoding='utf-8'))
    raw=json.loads((base/f'maps/{m}/province_polygons.json').read_text(encoding='utf-8'));rs=rows((base/f'maps/{m}/wc_world_map.txt').read_text(encoding='utf-8'))
    with zipfile.ZipFile(ROOT.parent/'World_Conquest_v201.zip')as z:
        old=json.loads(z.read(f'World_Conquest_v201/maps/{m}/province_polygons.json'))
        oldrows=rows(z.read(f'World_Conquest_v201/maps/{m}/wc_world_map.txt').decode())
    views=[]
    from shapely.geometry import Point
    rec=next(r for r in report['maps'] if r['map']==m);groups={}
    for n in rec['changed_ids']:
        label=rec['states'][n].split('|')[0];groups.setdefault(label,[]).append(n)
    for label,ids in sorted(groups.items()):
        ordered=sorted(ids,key=lambda n:shape_for(raw['polygons'][n]).area)
        chosen={ordered[round(i*(len(ordered)-1)/3)] for i in range(4)}
        chosen.update(n for n in ordered if n in rec.get('new_ids',[]) and len(chosen)<6)
        for n in sorted(chosen):
            g=shape_for(raw['polygons'][n])
            # Probe a true filled interior, not a display-border location.
            p=g.representative_point()
            views.append((len(views),label,(p.x,p.y),n,g.boundary.distance(p)>.005))
    for n in rec.get('retained_physical_islands',{}):
        g=shape_for(raw['polygons'][n])
        for part in sorted(g.geoms,key=lambda g:-g.area)[1:]:
            p=part.representative_point();views.append((len(views),'Existing physical island',(p.x,p.y),n,part.boundary.distance(p)>.005))
    if args.only_view is not None:views=[v for v in views if v[0]==args.only_view]
    centres=list({v[1]:v[2] for v in views}.values())
    cameras=[Camera(z).centered(centres[(i*len(centres)//8)%len(centres)],(800,600)).moved(i*13.5,i*7.5) for z in (1.5,3.,10.) for i in range(8)]
    ctx=moderngl.create_standalone_context(require=330);target=ctx.simple_framebuffer((800,600),components=4)
    precision=ctypes.c_int()
    ctypes.windll.opengl32.glGetIntegerv(0x0D50,ctypes.byref(precision))
    assert precision.value>=4, "Invalid GL_SUBPIXEL_BITS"
    captures={};stats={};rounding=[];checks=picks=ti=fow=selected=0
    try:
        for label,g in ([] if args.timing_only else [('before',geometry(m,old,oldrows)),('after',geometry(m,raw,rs))]):
            begin=time.perf_counter();prepared=prepare(g);prepare_ms=(time.perf_counter()-begin)*1000
            land=np.array([p.land for p in g.provinces]);names=[p.id for p in g.provinces]
            appearance={p.id:Appearance('same','same',(.4,.35,.25,1)if p.land else(.08,.14,.19,1),(.4,.35,.25,1))for p in g.provinces}
            scene=Snapshot(g.revision,0,appearance,dict.fromkeys(appearance,2),(),{})
            renderer=GLRenderer(ctx,prepared,scene,Background(),target=target)
            try:
                for i,feature,point,expected,stable in views:
                    for zoom in(1.5,10.):
                        camera=Camera(zoom).centered(point,(800,600)).moved(.5,.5)
                        raster,_,missing,rgb=audit(renderer,ctx,target,scene,camera,land)
                        covered=raster>=0;mask=covered&land[np.maximum(0,raster)]
                        if label=='before':captures[i,zoom]=(mask,covered)
                        else:
                            oldmask,oldcoverage=captures[i,zoom]
                            if not np.array_equal(mask,oldmask):
                                differences=[]
                                for y,x in np.argwhere(mask!=oldmask):
                                    w=camera.unproject((float(x)+.5,float(y)+.5));p=Point(*w);local=[]
                                    for n,rings in old['polygons'].items():
                                        if oldrows[n][1] in ('Sea Zone','Ocean'):continue
                                        if any(min(a for a,b in ring)-1<=w[0]<=max(a for a,b in ring)+1 and min(b for a,b in ring)-1<=w[1]<=max(b for a,b in ring)+1 for ring in rings):local.append(shape_for(rings))
                                    source=U(local)
                                    from shapely.geometry import box
                                    supports=[]
                                    for data in (old,raw):
                                        localfills=[]
                                        for rings in data['land_raster_cache']['polygons'].values():
                                            if any(min(a for a,b in ring)-.02<=w[0]<=max(a for a,b in ring)+.02 and min(b for a,b in ring)-.02<=w[1]<=max(b for a,b in ring)+.02 for ring in rings):localfills.append(shape_for(rings))
                                        supports.append(U(localfills))
                                    before_support,after_support=supports;distances=[g.boundary.distance(p) for g in supports]
                                    area=before_support.intersection(box(p.x-.01,p.y-.01,p.x+.01,p.y+.01)).symmetric_difference(after_support.intersection(box(p.x-.01,p.y-.01,p.x+.01,p.y+.01))).area
                                    raster_band=max(.001,.5/(2**precision.value*zoom))
                                    allowed=max(distances)<=raster_band and abs(distances[0]-distances[1])<=1e-8 and area<=1e-8 and before_support.covers(p)==after_support.covers(p)
                                    differences.append(dict(pixel=[int(x),int(y)],world=w,before_land=bool(oldmask[y,x]),after_land=bool(mask[y,x]),after_id=names[int(raster[y,x])] if raster[y,x]>=0 else None,source_land_covers=source.covers(p),source_coast_distance=source.boundary.distance(p),cached_coast_distances=distances,local_support_area_error=area,raster_band=raster_band,independently_verified_rounding=allowed))
                                (ROOT/f'validation_current/pixel_diagnostic_v202_{m}.json').write_text(json.dumps(dict(view=i,feature=feature,zoom=zoom,centre=point,pan=camera.pan,differences=differences),indent=2),encoding='utf-8')
                                assert all(d['independently_verified_rounding'] for d in differences),(i,feature,zoom,'substantive land pixels changed',differences)
                                rounding.extend(dict(view=i,feature=feature,zoom=zoom,**d) for d in differences)
                                assert len(rounding)<=25,'Exceeds existing boundary-pixel budget'
                            gaps=np.argwhere((raster<0)&oldcoverage)
                            assert not len(gaps),(i,feature,zoom,'new ID gap',gaps[:8].tolist(),point,camera.pan)
                            assert not len(missing),(i,feature,zoom,'missing sea stroke')
                            self_id=prepared.pick(point);assert self_id==expected,(feature,'CPU pick',self_id,expected)
                            if stable:
                                self_id=names[int(raster[300,400])];assert self_id==expected,(feature,zoom,'GPU pick',self_id,expected)
                                picks+=1
                            checks+=1
                        if (i<3 or feature.startswith('Germany local01') or feature=='Existing physical island') and zoom==10.:
                            Image.fromarray(rgb).save(ROOT/f'validation_current/natural_v202_{m}_{i:02}_{label}.png')
                if label=='after':
                    for i,feature,point,expected,stable in views[:3]:
                        camera=Camera(10.).centered(point,(800,600)).moved(.5,.5)
                        renderer.set_snapshot(replace(scene,visibility=dict.fromkeys(appearance,0)));renderer.draw(camera,(800,600));ctx.finish()
                        hidden=np.frombuffer(target.read(components=3),dtype='u1').reshape(600,800,3)[::-1]
                        assert np.max(np.abs(hidden[300,400].astype(int)-np.array([8,15,24])))<=1;ti+=1
                        _,_,missing,_=audit(renderer,ctx,target,replace(scene,visibility=dict.fromkeys(appearance,1)),camera,land)
                        assert not len(missing);fow+=1
                        renderer.set_snapshot(scene);renderer.draw(camera,(800,600));ctx.finish();plain=target.read(components=3)
                        renderer.set_snapshot(replace(scene,inspected=expected));renderer.draw(camera,(800,600));ctx.finish()
                        assert target.read(components=3)!=plain;selected+=1
                renderer.set_snapshot(scene);samples=[]
                for camera in cameras[:3]:renderer.draw(camera,(800,600));ctx.finish()
                for camera in cameras:
                    begin=time.perf_counter();renderer.draw(camera,(800,600));ctx.finish();samples.append((time.perf_counter()-begin)*1000)
                stats[label]=dict(array_bytes=prepared.stats['array_bytes'],triangles=prepared.stats['triangles'],border_instances=prepared.stats['border_instances'],prepare_ms=prepare_ms,gpu_ms=dict(samples=24,values_ms=samples,median=float(np.median(samples)),p95=float(np.percentile(samples,95)),maximum=max(samples)))
            finally:renderer.close()
            gc.collect()
        # Counterbalance sequential-run/thermal drift; both meshes remain loaded.
        prepared_pair={};renderers={};scenes={};timings={'before':[],'after':[]};batches=[]
        for label,payload,records in [('before',old,oldrows),('after',raw,rs)]:
            g=geometry(m,payload,records);prepared_pair[label]=prepare(g)
            app={p.id:Appearance('same','same',(.4,.35,.25,1)if p.land else(.08,.14,.19,1),(.4,.35,.25,1))for p in g.provinces}
            scenes[label]=Snapshot(g.revision,0,app,dict.fromkeys(app,2),(),{})
            renderers[label]=GLRenderer(ctx,prepared_pair[label],scenes[label],Background(),target=target)
        try:
            for label in ('before','after'):
                for camera in cameras:renderers[label].draw(camera,(800,600));ctx.finish()
            for label in ('before','after','after','before','after','before','before','after'):
                samples=[]
                for camera in cameras:
                    begin=time.perf_counter();renderers[label].draw(camera,(800,600));ctx.finish();samples.append((time.perf_counter()-begin)*1000)
                timings[label].extend(samples);batches.append(dict(label=label,median_ms=float(np.median(samples))))
        finally:
            for renderer in renderers.values():renderer.close()
        counterbalanced={label:dict(samples=len(values),median_ms=float(np.median(values)),p95_ms=float(np.percentile(values,95)),maximum_ms=max(values),values_ms=values)for label,values in timings.items()}
        counterbalanced['batches']=batches
        counterbalanced['regions']=list(dict.fromkeys(v[1] for v in views))
        counterbalanced['workload']={label:dict(array_bytes=p.stats['array_bytes'],triangles=p.stats['triangles'],border_instances=p.stats['border_instances']) for label,p in prepared_pair.items()}
        result=dict(passed=True,map=m,device=ctx.info['GL_RENDERER'],sampled_changes=len(views),views=checks,strict_gpu_picks=picks,ti_checks=ti,fow_checks=fow,selection_checks=selected,exact_land_pixels=not rounding,boundary_rounding_pixels=rounding,raster_subpixel_bits=precision.value,boundary_policy='At most25 pixels; within max(0.001 map units, half a device subpixel / zoom); independent before/after support area and distance error <=1e-8; unchanged classification; no interior gaps',no_new_gaps=True,no_missing_water_strokes=True,workload=stats,counterbalanced=counterbalanced,manual_gui_tested=False,measurement_only=args.timing_only)
        if args.timing_only:result.update(exact_land_pixels=None,no_new_gaps=None,no_missing_water_strokes=None)
        (ROOT/f"validation_current/natural_pixels_v202_{m}{'_timing' if args.timing_only else '_view'+str(args.only_view) if args.only_view is not None else ''}.json").write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result),flush=True)
    finally:target.release();ctx.release()


if __name__=='__main__':main()
