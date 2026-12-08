"""Actual GPU coverage, junction-stroke and picking checks on all live maps."""
import base64,collections,json,sys,zipfile,zlib
from dataclasses import replace
from pathlib import Path
import numpy as np,moderngl
from PIL import Image
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from renderer_next.contracts import MapGeometry,Province,Snapshot,Appearance,Camera
from renderer_next.source import load_map
from renderer_next.geometry import prepare
from renderer_next.gl_backend import GLRenderer

def ids(renderer,width,height):
    rgba=np.frombuffer(renderer.id_frame.read(components=4),dtype='u1').reshape(height,width,4).astype('i4')
    return (rgba[:,:,0]+256*rgba[:,:,1]+65536*rgba[:,:,2]-1)[::-1]

def open_nodes(rows,size):
    # Unique undirected coordinates: multiple owner classifications cannot make
    # a broken geometric endpoint look connected by merely counting twice.
    edges=np.round(rows[:,:4],3).copy()
    reverse=(edges[:,0]>edges[:,2])|((edges[:,0]==edges[:,2])&(edges[:,1]>edges[:,3]))
    edges[reverse]=edges[reverse][:,[2,3,0,1]]
    edges=np.unique(edges,axis=0).reshape(-1,2)
    points,counts=np.unique(edges,axis=0,return_counts=True)
    return {tuple(p) for p,c in zip(points,counts) if c==1 and .01<p[0]<size[0]-.01 and .01<p[1]<size[1]-.01}

def main():
    class Background:
        def tiles(self,*args):return ()
    report=json.loads((ROOT/'validation_current/water_cleanup_v162.json').read_text());results=[]
    ctx=moderngl.create_standalone_context(require=330);width,height=800,600;target=ctx.simple_framebuffer((width,height),components=4)
    try:
        with zipfile.ZipFile(ROOT.parent/'World_Conquest_v161.zip') as archive:
            for m,change in report.items():
                current,_,_=load_map(m);prefix=f'World_Conquest_v161/maps/{m}/';payload=json.loads(archive.read(prefix+'province_polygons.json'))
                rows={v[0]:v for line in archive.read(prefix+'wc_world_map.txt').decode('utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for v in [[s.strip() for s in line.split('|')]]}
                old=MapGeometry(m,current.size,'before',tuple(Province(p,rows[p][1],payload['polygons'][p],tuple(map(float,rows[p][2:4]))) for p in sorted(rows)),zlib.decompress(base64.b64decode(payload['render_borders']['data'])))
                old_names=[p.id for p in old.provinces];new_names=[p.id for p in current.provinces];lookup={p:i for i,p in enumerate(new_names)};aliases=change['aliases']
                prepared_old=prepare(old);prepared_new=prepare(current)
                before_nodes=open_nodes(prepared_old.borders,old.size);after_nodes=open_nodes(prepared_new.borders,current.size)
                new_open=after_nodes-before_nodes
                # Any newly exposed endpoints are inspected below, not silently
                # claimed to be repaired through fill expansion.
                chosen=sorted(aliases);chosen=[chosen[i] for i in sorted({0,len(chosen)//2,len(chosen)-1})] if chosen else []
                views=[('merge'+str(i),old.provinces[old_names.index(p)].center) for i,p in enumerate(chosen)]
                degrees=collections.defaultdict(set)
                for x,y,u,v,a,b in prepared_new.borders:
                    if b>=0:
                        for point in ((round(float(x),3),round(float(y),3)),(round(float(u),3),round(float(v),3))):degrees[point].update((int(a),int(b)))
                junctions=sorted(p for p,owners in degrees.items() if len(owners)>=3)
                if junctions:views.append(('junction',junctions[len(junctions)//2]))
                inspections=json.loads((ROOT/'validation_current/border_nodes_v162.json').read_text())
                views.extend(('repair'+str(i),entry['point']) for i,entry in enumerate(inspections.get(m,[])))
                captures={};stroke_samples=probes=0
                for label,g,prepared in (('before',old,prepared_old),('after',current,prepared_new)):
                    appearance={p.id:Appearance('Same','Same',(.55,.45,.28,1.) if p.land else (.12,.25,.32,1.),(.55,.45,.28,1.) if p.land else (.12,.25,.32,1.)) for p in g.provinces}
                    scene=Snapshot(g.revision,0,appearance,dict.fromkeys(appearance,2),(),{'borders':False})
                    renderer=GLRenderer(ctx,prepared,scene,Background(),target=target);land=np.array([p.land for p in g.provinces])
                    try:
                        for name,centre in views:
                            for zoom in (1.5,10.):
                                key=(name,zoom);camera=Camera(zoom).centered(centre,(width,height))
                                renderer.set_snapshot(scene);renderer.draw(camera,(width,height));ctx.finish();raster=ids(renderer,width,height)
                                mask=np.where(raster>=0,land[np.clip(raster,0,len(land)-1)],False)
                                plain=np.frombuffer(target.read(components=3),dtype='u1').reshape(height,width,3)[::-1].copy()
                                renderer.set_snapshot(replace(scene,revision=1,options={'borders':True}));renderer.draw(camera,(width,height));ctx.finish()
                                bordered=np.frombuffer(target.read(components=3),dtype='u1').reshape(height,width,3)[::-1].copy()
                                if label=='before':captures[key]=(mask,raster>=0,int(raster[height//2,width//2]))
                                else:
                                    assert np.array_equal(captures[key][0],mask),(m,key,'land coverage changed')
                                    assert np.array_equal(captures[key][1],raster>=0),(m,key,'coverage hole')
                                    previous=captures[key][2];actual=int(raster[height//2,width//2])
                                    if previous>=0 and not name.startswith('repair'):
                                        expected=aliases.get(old_names[previous],old_names[previous]);assert actual>=0 and new_names[actual]==expected,(m,key,'picking changed',expected);probes+=1
                                    # Every sampled retained stroke midpoint has
                                    # actual nonzero pixel contrast at both zooms.
                                    mids=(prepared.borders[:,:2]+prepared.borders[:,2:4])/2;screen=mids*zoom+np.asarray(camera.pan)
                                    candidates=np.flatnonzero((screen[:,0]>4)&(screen[:,0]<width-4)&(screen[:,1]>4)&(screen[:,1]<height-4))
                                    for i in candidates[::max(1,len(candidates)//60)]:
                                        x,y=np.round(screen[i]).astype(int);assert np.any(bordered[y-2:y+3,x-2:x+3]!=plain[y-2:y+3,x-2:x+3]),(m,key,'missing stroke',i);stroke_samples+=1
                                    if name.startswith('repair'):
                                        x,y=width//2,height//2
                                        assert np.any(bordered[y-2:y+3,x-2:x+3]!=plain[y-2:y+3,x-2:x+3]),(m,key,'uncovered repaired endpoint')
                                    if zoom==10.:Image.fromarray(bordered).save(ROOT/f'validation_current/water_{m}_{name}_v162.png')
                    finally:renderer.close()
                result=dict(map=m,geometry_revision=current.revision,passed=True,views=len(views)*2,land_pixels_exact=True,coverage_pixels_exact=True,picking_probes=probes,stroke_midpoint_samples=stroke_samples,old_open_nodes=len(before_nodes),new_open_nodes=len(after_nodes),newly_exposed_nodes=[[float(x) for x in p] for p in sorted(new_open)],array_bytes_before=prepared_old.stats['array_bytes'],array_bytes_after=prepared_new.stats['array_bytes'])
                results.append(result);print({k:v for k,v in result.items() if k!='newly_exposed_nodes'},'newly exposed nodes',len(new_open),flush=True)
        (ROOT/'validation_current/water_pixels_v162.json').write_text(json.dumps(dict(passed=True,device=ctx.info['GL_RENDERER'],maps=results),indent=2),encoding='utf-8')
    finally:target.release();ctx.release()
if __name__=='__main__':main()
