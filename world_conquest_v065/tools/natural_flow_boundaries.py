"""Coast-guided continuous shared-boundary deformation, offline only.

One field moves every neighbour's common coordinates identically. Coastal and
frame guard bands stay exact; centres, IDs, links and location data never move.
"""
import argparse,hashlib,json,math,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))

def polygon_hash(polygons):
    return hashlib.sha256(json.dumps(polygons,sort_keys=True,separators=(',',':')).encode()).hexdigest()

def flow_field(polygons,rows,size,config,fixed_points=(),protected_edges=(),protected_boxes=()):
    import numpy as np
    from PIL import Image,ImageDraw,ImageFilter
    step=config['grid_step'];width,height=size
    shape=(math.ceil(width/step)+1,math.ceil(height/step)+1)
    land=Image.new('L',shape);draw=ImageDraw.Draw(land)
    for p,rings in polygons.items():
        if rows[p][1] not in ('Sea Zone','Ocean'):
            for ring in rings:draw.polygon([(x/step,y/step) for x,y in ring],fill=255)
    values=np.asarray(land,dtype='f8')/255
    coast=np.asarray(land.filter(ImageFilter.MaxFilter(3)))!=np.asarray(land.filter(ImageFilter.MinFilter(3)))
    frontier=Image.fromarray((coast*255).astype('uint8'))
    guard=ImageDraw.Draw(frontier)
    for x,y,u,v in protected_edges:guard.line((x/step,y/step,u/step,v/step),fill=255,width=1)
    distance=np.full(values.shape,config['coast_anchor']+config['coast_transition']+step)
    for i in range(math.ceil((config['coast_anchor']+config['coast_transition'])/step)+1):
        reached=np.asarray(frontier)>0;distance[reached]=np.minimum(distance[reached],i*step)
        frontier=frontier.filter(ImageFilter.MaxFilter(3))
    ramp=np.sin(np.clip((distance-config['coast_anchor'])/config['coast_transition'],0,1)*math.pi/2)**2
    y,x=np.indices(values.shape);x=x*step;y=y*step
    frame=np.minimum.reduce((x,y,width-x,height-y))
    ramp*=np.sin(np.clip((frame-config.get('frame_anchor',2*step))/64,0,1)*math.pi/2)**2
    density=np.asarray(land.filter(ImageFilter.GaussianBlur(12)),dtype='f8')/255
    gy,gx=np.gradient(density,step);norm=np.sqrt(gx*gx+gy*gy+.002**2)
    # Broad open-water arcs blend into tangential motion along coastal shelves.
    water_x=.55*np.sin(y/180)+.25*np.cos((x+y)/310)-.8*gy/norm
    water_y=.4*np.sin(x/230)+.2*np.sin((x-y)/270)+.8*gx/norm
    land_x=.65*np.sin(y/63+x/137)+.35*np.cos(x/49-y/101)
    land_y=.6*np.sin(x/79-y/119)+.4*np.cos(y/57+x/153)
    def smooth(array):
        sigma=config.get('field_smoothing',2.);radius=math.ceil(sigma*3)
        k=np.arange(-radius,radius+1);weights=np.exp(-k*k/(2*sigma*sigma));weights/=weights.sum()
        for axis in (0,1):
            padding=[(0,0),(0,0)];padding[axis]=(radius,radius)
            padded=np.pad(array,padding,mode='edge');length=array.shape[axis]
            array=sum(w*(padded[i:i+length,:] if axis==0 else padded[:,i:i+length]) for i,w in enumerate(weights))
        return array
    dx=ramp*smooth(np.where(values>.5,config['land_amplitude']*land_x,config['water_amplitude']*water_x))
    dy=ramp*smooth(np.where(values>.5,config['land_amplitude']*land_y,config['water_amplitude']*water_y))
    for px,py in fixed_points:
        a=max(0,math.floor((px-40)/step));b=min(shape[0],math.ceil((px+40)/step)+1)
        c=max(0,math.floor((py-40)/step));d=min(shape[1],math.ceil((py+40)/step)+1)
        radius=np.hypot(x[c:d,a:b]-px,y[c:d,a:b]-py)
        hold=np.sin(np.clip((radius-12)/24,0,1)*math.pi/2)**2
        dx[c:d,a:b]*=hold;dy[c:d,a:b]*=hold
    for a,b,c,d in protected_boxes:
        distance=np.maximum.reduce((a-x,x-c,b-y,y-d,np.zeros_like(x)))
        hold=np.sin(np.clip((distance-2*step)/40,0,1)*math.pi/2)**2
        dx*=hold;dy*=hold
    # Bound the triangular field's Jacobian by maximum cell derivative norms.
    # ||D displacement||<1 prevents folding; leave a wide safety margin.
    ux=np.maximum(np.abs(np.diff(dx,axis=1)[:-1]),np.abs(np.diff(dx,axis=1)[1:]))/step
    vx=np.maximum(np.abs(np.diff(dy,axis=1)[:-1]),np.abs(np.diff(dy,axis=1)[1:]))/step
    uy=np.maximum(np.abs(np.diff(dx,axis=0)[:,:-1]),np.abs(np.diff(dx,axis=0)[:,1:]))/step
    vy=np.maximum(np.abs(np.diff(dy,axis=0)[:,:-1]),np.abs(np.diff(dy,axis=0)[:,1:]))/step
    bound=float(np.sqrt(ux*ux+vx*vx+uy*uy+vy*vy).max());scale=min(1,config['max_gradient']/max(bound,1e-12))
    return np.stack((dx*scale,dy*scale),axis=2),dict(raw_gradient_bound=bound,gradient_bound=bound*scale,field_scale=scale,max_displacement=float(np.hypot(dx,dy).max()*scale))

def deform(polygons,rows,size,config,scale=1.,fixed_points=(),protected_edges=(),protected_boxes=()):
    import numpy as np
    field,report=flow_field(polygons,rows,size,config,fixed_points,protected_edges,protected_boxes);step=config['grid_step']
    result={};maximum=0.
    for p,rings in polygons.items():
        result[p]=[]
        for ring in rings:
            points=[]
            for a,b in zip(ring,ring[1:]+ring[:1]):
                lo,hi=sorted((a,b));cuts={0.,1.}
                ix0=max(0,math.floor(min(a[0],b[0])/step));ix1=min(field.shape[1]-1,math.ceil(max(a[0],b[0])/step))
                iy0=max(0,math.floor(min(a[1],b[1])/step));iy1=min(field.shape[0]-1,math.ceil(max(a[1],b[1])/step))
                if field[iy0:iy1+1,ix0:ix1+1].any():
                    # Split at the fixed triangular field mesh, not per-edge
                    # lengths. Long edges and their neighbours' subdivisions
                    # then undergo the identical piecewise-affine mapping.
                    for u,v in ((lo[0],hi[0]),(lo[1],hi[1]),(lo[0]-lo[1],hi[0]-hi[1])):
                        if abs(v-u)<1e-12:continue
                        for k in range(math.ceil(min(u,v)/step),math.floor(max(u,v)/step)+1):
                            t=(k*step-u)/(v-u)
                            if 1e-12<t<1-1e-12:cuts.add(t)
                values=sorted(cuts,reverse=a>b)
                points.extend(tuple(lo) if t==0 else tuple(hi) if t==1 else (round(lo[0]+(hi[0]-lo[0])*t,9),round(lo[1]+(hi[1]-lo[1])*t,9)) for t in values[:-1])
            xy=np.asarray(points,dtype='f8');grid=xy/step
            ix=np.clip(np.floor(grid[:,0]).astype(int),0,field.shape[1]-2);iy=np.clip(np.floor(grid[:,1]).astype(int),0,field.shape[0]-2)
            tx=np.clip(grid[:,0]-ix,0,1)[:,None];ty=np.clip(grid[:,1]-iy,0,1)[:,None]
            a=field[iy,ix];b=field[iy,ix+1];c=field[iy+1,ix];d=field[iy+1,ix+1]
            delta=np.where(tx>=ty,a+tx*(b-a)+ty*(d-b),a+ty*(c-a)+tx*(d-c))*scale
            maximum=max(maximum,float(np.hypot(delta[:,0],delta[:,1]).max()))
            moved=xy+delta
            # Zero-field points retain their exact source float representation.
            result[p].append([[float(x),float(y)] if dx==0 and dy==0 else [round(float(x),9),round(float(y),9)] for (x,y),(dx,dy) in zip(moved,delta)])
    report.update(scale=scale,max_displacement=maximum,vertices_before=sum(len(r) for rs in polygons.values() for r in rs),vertices_after=sum(len(r) for rs in result.values() for r in rs))
    return result,report

def repair_precision(before,after,old):
    from tools.australia_testing import geometry_tools,parts,rings
    Polygon,_,union=geometry_tools()
    import shapely
    repaired=[];new={}
    for p,rs in after.items():
        bad=any(Polygon(a).is_valid and not Polygon(b).is_valid for a,b in zip(before[p],rs))
        shape=union([Polygon(r).buffer(0) for r in rs])
        fractured=sum(s.area>1e-6 for s in parts(shape))>sum(s.area>1e-6 for s in parts(old[p]))
        if bad or fractured:
            clean=shapely.set_precision(shape,1e-6 if fractured else 1e-8)
            if fractured and sum(s.area>1e-6 for s in parts(clean))>sum(s.area>1e-6 for s in parts(old[p])):
                clean=clean.buffer(1e-6,join_style=2).buffer(-1e-6,join_style=2)
            if shape.symmetric_difference(clean).area>max(1e-5,min(.01,shape.length*2e-6)):raise ValueError('Precision repair exceeds microscopic area: '+p)
            after[p]=rings(clean);shape=clean;repaired.append(p)
        new[p]=shape
    return new,repaired

def validate(before,after,rows,shapes=None,protected_edges=()):
    from tools.australia_testing import geometry_tools,parts
    Polygon,_,union=geometry_tools()
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    if len(before)>100:print('Audit: province shapes',flush=True)
    old,new=shapes if shapes is not None else ({p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in before.items()},{p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in after.items()})
    invalid=[p for p in before if all(Polygon(r).is_valid for r in before[p]) and any(not Polygon(r).is_valid for r in after[p])]
    displaced=[p for p in before if old[p].covers(Point(float(rows[p][2]),float(rows[p][3]))) and not new[p].covers(Point(float(rows[p][2]),float(rows[p][3])))]
    fractured=[p for p in before if sum(s.area>1e-6 for s in parts(new[p]))>sum(s.area>1e-6 for s in parts(old[p]))]
    names=list(new);tree=STRtree(list(new.values()));overlaps=[]
    import shapely
    shapely.prepare(list(new.values()))
    if len(before)>100:print('Audit: local overlap and connectivity',flush=True)
    for p in names:
        for index in tree.query(new[p]):
            q=names[int(index)]
            if p>=q:continue
            if not new[p].intersects(new[q]) or new[p].touches(new[q]):continue
            previous=shapely.intersection(old[p],old[q],grid_size=1e-8).area
            increase=shapely.intersection(new[p],new[q],grid_size=1e-8).area-previous
            if increase>max(1e-4,previous*.55):overlaps.append((p,q,increase))
    from PIL import Image,ImageDraw,ImageChops
    width=math.ceil(max(x for rs in before.values() for r in rs for x,y in r))+1
    height=math.ceil(max(y for rs in before.values() for r in rs for x,y in r))+1
    def coverage(source,land_only):
        image=Image.new('1',(width,height));draw=ImageDraw.Draw(image)
        for p,rs in source.items():
            if land_only and rows[p][1] in ('Sea Zone','Ocean'):continue
            for r in rs:draw.polygon([tuple(xy) for xy in r],fill=1)
        return image
    delta={kind:ImageChops.logical_xor(coverage(before,land),coverage(after,land)).histogram()[-1] for kind,land in (('all',False),('land',True))}
    if len(before)>100:print('Audit: physical coast',flush=True)
    if len(protected_edges):
        import numpy as np
        points=[];owners=[]
        for p,rs in before.items():
            if rows[p][1] in ('Sea Zone','Ocean'):continue
            for r in rs:points.extend(r);owners.extend([p]*len(r))
        edges_tree=STRtree(shapely.linestrings(np.asarray(protected_edges).reshape(-1,2,2)))
        hits=edges_tree.query(shapely.points(np.asarray(points)),predicate='dwithin',distance=.01)
        indices=np.unique(hits[0]);after_keys={}
        changed=[]
        for i in indices:
            p=owners[i]
            if p not in after_keys:after_keys[p]={(round(x,7),round(y,7)) for r in after[p] for x,y in r}
            x,y=points[i]
            if (round(x,7),round(y,7)) not in after_keys[p]:changed.append((p,x,y))
        if invalid or displaced or fractured or overlaps or changed:
            raise ValueError(str(dict(invalid=invalid[:4],displaced=displaced[:4],fractured=fractured[:4],overlaps=overlaps[:4],changed_coast_vertices=changed[:4])))
        return dict(new_invalid=0,new_displaced_centres=0,new_disconnected=0,increased_overlaps=0,protected_coast_vertices=len(indices),changed_coast_vertices=0,coverage_pixel_delta=delta,existing_disconnected_water=sum(len(parts(old[p]))>1 for p in old if rows[p][1] in ('Sea Zone','Ocean')))
    land=[p for p in before if rows[p][1] not in ('Sea Zone','Ocean')]
    def physical_coast(shapes):
        merged=shapely.union_all([shapes[p] for p in land],grid_size=.001)
        # Diagnostic only: microscopic interior join slits are not physical
        # coastline. Preserve lakes; ignore holes below a tenth of a map pixel².
        merged=merged.buffer(.005,join_style=2).buffer(-.005,join_style=2)
        return union([Polygon(p.exterior,[r for r in p.interiors if Polygon(r).area>=.1]) for p in parts(merged)])
    old_coast,new_coast=physical_coast(old),physical_coast(new)
    coast_delta=old_coast.symmetric_difference(new_coast).area
    coast_shift=old_coast.boundary.hausdorff_distance(new_coast.boundary)
    if invalid or displaced or fractured or overlaps or coast_delta>.05 or coast_shift>.01:
        raise ValueError(str(dict(invalid=invalid[:4],displaced=displaced[:4],fractured=fractured[:4],overlaps=overlaps[:4],coast_area_delta=coast_delta,coast_shift=coast_shift,coverage_pixel_delta=delta)))
    return dict(new_invalid=0,new_displaced_centres=0,new_disconnected=0,increased_overlaps=0,coast_area_delta=coast_delta,coast_hausdorff=coast_shift,coverage_pixel_delta=delta,existing_disconnected_water=sum(len(parts(old[p]))>1 for p in old if rows[p][1] in ('Sea Zone','Ocean')))

def process(map_id,commit=False,authoring_checkpoint=None):
    from core.map_editor_document import MapDocument
    path=ROOT/'maps'/map_id/'wc_world_map.txt';document=MapDocument(path);payload=document.geometry
    if authoring_checkpoint is not None:
        # Explicit refinement from verified unwarped geometry, never stack fields.
        if payload.get('natural_flow',{}).get('result_sha256')!=polygon_hash(payload['polygons']):raise ValueError('Current geometry has manual edits; preserve them before refinement')
        if set(authoring_checkpoint['polygons'])!=set(payload['polygons']):raise ValueError('Checkpoint province identities differ')
        if polygon_hash(authoring_checkpoint['polygons'])!=payload['natural_flow']['source_sha256']:raise ValueError('Checkpoint is not the recorded authoring source')
        payload={**payload,**{k:authoring_checkpoint[k] for k in ('polygons','render_borders') if k in authoring_checkpoint}}
        payload.pop('natural_flow',None)
    config=json.loads((ROOT/'data/scenarios/boundary_flow.json').read_text());before=payload['polygons'];source_hash=polygon_hash(before)
    if payload.get('natural_flow',{}).get('result_sha256')==source_hash:return dict(map=map_id,skipped_already_applied=True)
    if payload.get('natural_flow'):raise ValueError('Edited flow output: choose an unwarped authoring checkpoint first')
    from tools.australia_testing import geometry_tools
    Polygon,_,union=geometry_tools()
    from shapely.geometry import Point
    old={p:union([Polygon(r).buffer(0) for r in rs]) for p,rs in before.items()}
    fixed=[]
    protected=[]
    if payload.get('render_borders'):
        import base64,zlib,numpy as np
        borders=np.frombuffer(zlib.decompress(base64.b64decode(payload['render_borders']['data'])),dtype='<f4').reshape(-1,6)
        protected=borders[borders[:,5]<0,:4].tolist()
    for p,s in old.items():
        point=Point(float(document.rows[p][2]),float(document.rows[p][3]))
        amplitude=config['water_amplitude'] if document.rows[p][1] in ('Sea Zone','Ocean') else config['land_amplitude']
        if s.covers(point) and s.boundary.distance(point)<amplitude+1:fixed.append((point.x,point.y))
    attempts=[];boxes={};audit=None
    for scale in (1.,.5,.25):
        for refinement in range(4):
            after,report=deform(before,document.rows,(document.width,document.height),config,scale,fixed,protected,boxes.values())
            new,repaired=repair_precision(before,after,old)
            from tools.australia_testing import parts
            fragile=[p for p in before if sum(s.area>1e-6 for s in parts(new[p]))>sum(s.area>1e-6 for s in parts(old[p])) and p not in boxes]
            if fragile:
                boxes.update({p:old[p].bounds for p in fragile});print('Preserve fragile regions: '+str(fragile),flush=True);continue
            report.update(anchored_locations=len(fixed),protected_coast_segments=len(protected),microscopic_repairs=repaired,preserved_fragile_regions=sorted(boxes))
            print('Flow candidate '+str(report),flush=True)
            try:audit=validate(before,after,document.rows,(old,new),protected);break
            except ValueError as error:
                attempts.append(str(error));print('Rejected: '+str(error),flush=True);break
        if audit is not None:break
    if audit is None:raise ValueError('No safe flow scale: '+str(attempts))
    payload['polygons']=after
    for key in ('render_borders','render_outlines','shared_edges','water_boundaries'):payload.pop(key,None)
    payload['natural_flow']=dict(release='v157',source_sha256=source_hash,result_sha256=polygon_hash(after),config=config,report=report)
    target=path.with_name('province_polygons.json') if commit else ROOT/f'validation_current/flow_v157_{map_id}_candidate.json'
    target.write_text(json.dumps(payload,separators=(',',':')))
    result=dict(map=map_id,committed=commit,flow=report,audit=audit,rejected_attempts=attempts)
    (ROOT/f'validation_current/flow_v157_{map_id}.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2),flush=True)
    if commit:
        from tools.build_render_outlines import build
        build(map_id)
        provenance=path.with_name('provenance.json')
        if provenance.exists():
            record=json.loads(provenance.read_text());record['boundary_flow']=payload['natural_flow'];provenance.write_text(json.dumps(record,indent=2))
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--map',required=True);parser.add_argument('--commit',action='store_true');args=parser.parse_args();process(args.map,args.commit)
