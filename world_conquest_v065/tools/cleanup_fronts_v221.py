"""Offline mainland-fragment cleanup, micro merges and FRAN/BRET/BURG fronts."""
import copy,hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import geometry,parts,encode_compact,U
from tools.southward_v216 import dump
from tools.national_only_v220 import rebuild
from core.map_editor_document import MapDocument
from shapely.geometry import Point
from shapely.strtree import STRtree
MAP=sys.argv[sys.argv.index('--map')+1] if '--map' in sys.argv else 'world_1400'
STAGE=ROOT/f'validation_current/cleanup_v221_{MAP}_candidate'

def load(p):return json.loads(p.read_text(encoding='utf-8-sig'))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def safe(g):
    encoded=encode_compact(g)
    return encoded if geometry(encoded).symmetric_difference(g).area<1e-8 else None

def exact_pack(g):
    encoded=safe(g)
    if encoded is None:
        from shapely import constrained_delaunay_triangles
        encoded=[[list(xy) for xy in t.exterior.coords[:-1]] for t in parts(constrained_delaunay_triangles(g))]
        assert geometry(encoded).symmetric_difference(g).area<1e-8,'Merged positive-ring encoding changed support'
    return encoded

def preserve_areas(d,aliases):
    """Repair affected memberships only; retain authored Area IDs and names."""
    payload=load(ROOT/'data/scenarios/areas.json')['maps'][MAP];areas=payload['areas'];out={}
    for key,source in areas.items():
        area=copy.deepcopy(source);nodes=set(area['provinces'])-set(aliases)
        if not nodes:continue
        if not set(area['provinces'])&set(aliases):out[key]=area;continue
        graph={p:set(filter(None,d.rows[p][5].split(';')))&nodes for p in nodes}
        for a,b in area.get('links',[]):
            a,b=aliases.get(a,a),aliases.get(b,b)
            if a in nodes and b in nodes and a!=b:graph[a].add(b);graph[b].add(a)
        pending=set(nodes);groups=[]
        while pending:
            seen={min(pending)};todo=list(seen);pending-=seen
            while todo:
                for q in graph[todo.pop()]&pending:seen.add(q);pending.remove(q);todo.append(q)
            groups.append(seen)
        for i,group in enumerate(sorted(groups,key=lambda g:-len(g))):
            item=copy.deepcopy(area);item['provinces']=sorted(group);item['links']=[[a,b] for a in sorted(group) for b in sorted(graph[a]&group) if a<b]
            if len(group)<3:item['exception']='Small remainder after same-owner microprovince merge'
            out[key if i==0 else key+f'-merge-{i+1:02d}']=item
    payload['areas']=out;d.catalogs['areas.json']['maps'][MAP]=payload

def author():
    path=ROOT/f'maps/{MAP}/province_polygons.json';original=load(path)
    assert sha(path)==load(ROOT/'BASELINE_V220.json')['sha256'][f'maps/{MAP}/province_polygons.json']
    d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt');oldrows=copy.deepcopy(d.rows)
    shapes={p:geometry(r) for p,r in d.geometry['polygons'].items() if d.rows[p][1] not in ('Sea Zone','Ocean')}
    audit=load(ROOT/'validation_current/cleanup_v221_audit.json')[MAP];transfers=[];retained=[]
    for f in sorted(audit['accidental_mainland_candidates'],key=lambda f:f['area']):
        p=f['id'];g=shapes[p];pieces=parts(g);piece=min(pieces,key=lambda g:abs(g.area-f['area']))
        if abs(piece.area-f['area'])>1e-6:continue
        anchor=Point(*map(float,d.rows[p][2:4]));candidates=[]
        for q in f['neighbors']:
            if d.rows[q][4]!=d.rows[p][4] or json.loads(d.rows[q][10])['tag']!=json.loads(d.rows[p][10])['tag']:continue
            if any(bool(json.loads(d.rows[q][12]).get(k))!=bool(json.loads(d.rows[p][12]).get(k)) for k in ('impassable','uninhabited')):continue
            edge=piece.boundary.intersection(shapes[q].boundary.buffer(1e-7)).length
            if edge>.001:candidates.append((-edge,piece.centroid.distance(shapes[q].representative_point()),q))
        if piece.covers(anchor) or piece.area>g.area*.35 or not candidates:
            retained.append(dict(**f,reason='Anchor, substantial historical component, or no same-owner recipient'));continue
        q=min(candidates)[2];pair=[g.difference(piece),shapes[q].union(piece)]
        if len(parts(pair[1]))>len(parts(shapes[q])) or not pair[0].is_valid or not pair[1].is_valid:
            retained.append(dict(**f,reason='Inexact contact/topology guard'));continue
        packed=[safe(s) for s in pair]
        if any(s is None for s in packed):retained.append(dict(**f,reason='Positive-ring encoding guard'));continue
        for n,s,r in zip((p,q),pair,packed):shapes[n]=s;d.geometry['polygons'][n]=r
        transfers.append(dict(from_province=p,province=q,area=piece.area,kind='same-landmass secondary piece; genuine islands excluded'))
    selected={p for p,r in d.rows.items() if r[4] in ('FRAN','BRET','BURG')} if MAP=='world_1400' else set()
    fronts=rebuild(d,selected=selected) if selected else dict(geographic_fits=[],cartographic_fits=[],changed_ids=[],skipped={})
    changed=sorted({n for e in transfers for n in (e['from_province'],e['province'])}|set(fronts['changed_ids']))
    # Keep abstract/special and water routes; reconcile changed ordinary contacts.
    metadata=load(ROOT/'data/content/wc_connection_types.json');after={p:geometry(d.geometry['polygons'][p]) for p in shapes}
    for p,r in d.rows.items():
        for q in list(filter(None,r[5].split(';'))):
            if q<=p or (p not in changed and q not in changed) or p not in shapes or q not in shapes:continue
            key='|'.join((p,q));oldcontact=geometry(original['polygons'][p]).boundary.intersection(geometry(original['polygons'][q]).boundary).length
            if key not in metadata and oldcontact>.001 and after[p].distance(after[q])>1e-6:
                for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(n for n in d.rows[a][5].split(';') if n!=b)
    ids=list(after);tree=STRtree(list(after.values()))
    for p in changed:
        if json.loads(d.rows[p][12]).get('impassable'):continue
        for i in tree.query(after[p].envelope.buffer(1e-7)):
            q=ids[int(i)]
            if p==q or json.loads(d.rows[q][12]).get('impassable'):continue
            if after[p].boundary.intersection(after[q].boundary.buffer(1e-7)).length>.001:
                for a,b in ((p,q),(q,p)):d.rows[a][5]=';'.join(sorted(set(filter(None,d.rows[a][5].split(';')))|{b}))
    report=dict(release='v221',map=MAP,source_sha256=sha(path),changed_ids=changed,new_ids=[],removed_ids=[],front_neighbours=[],allocation_states={p:p for p in changed},states={p:('France' if p in selected else 'Cleanup') for p in changed},national_fronts=fronts,geographic_province_fits=[],islets_preserved_whole=transfers,fragment_transfers=transfers,retained_fragments=retained,selected_front_ids=sorted(selected))
    d.validate();dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry)
    (STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text(),encoding='utf-8');dump(STAGE/'report.json',report)
    print(MAP,'transfers',len(transfers),'retained',len(retained),'national fronts',len(fronts['cartographic_fits']),flush=True)

def finish():
    # Bake same-ID changes first; merges then concatenate their guarded fills.
    from tools.regional_mesh_bake import bake
    report=load(STAGE/'report.json')
    if report['changed_ids']:bake(ROOT,STAGE,'v221',map_id=MAP,build_borders=False)
    report=load(STAGE/'report.json');d=MapDocument(ROOT/f'maps/{MAP}/wc_world_map.txt')
    d.geometry=load(STAGE/f'maps/{MAP}/province_polygons.json')
    d.rows={r[0]:r for line in (STAGE/f'maps/{MAP}/wc_world_map.txt').read_text(encoding='utf-8-sig').splitlines() if '|' in line and not line.startswith((';','#')) for r in [[v.strip() for v in line.split('|')]]}
    from tools import remove_microprovinces_v180 as micro
    snapshot=dict(d.geometry,land_raster_cache=copy.deepcopy(d.geometry['land_raster_cache']))
    micro._SOURCE_GEOMETRY[MAP]=snapshot;original_neighbours=micro.neighbours
    hubs={h['province'] for h in d.catalogs['historical_markets.json']['maps'][MAP]}
    def same_owner(ss):
        adj=original_neighbours(ss)
        return {p:{q for q in qs if d.rows[p][4]==d.rows[q][4] and json.loads(d.rows[p][10])['tag']==json.loads(d.rows[q][10])['tag'] and not (p in hubs and q in hubs)} for p,qs in adj.items()}
    micro.neighbours=same_owner
    original_pack=micro.encode_compact;micro.encode_compact=exact_pack
    try:merges=micro.consolidate(d)
    finally:micro.neighbours=original_neighbours;micro.encode_compact=original_pack
    aliases=merges['aliases']
    # Reconcile references omitted by the historical merger: Areas, names and markets.
    for p in aliases:d.catalogs['province_names.json']['maps'][MAP].pop(p,None)
    market=d.catalogs['historical_markets.json'];assignments=market.get('assignments',{}).get(MAP,{})
    for p,q in aliases.items():
        if p in assignments:assignments.setdefault(q,assignments[p]);assignments.pop(p)
    for hub in market['maps'][MAP]:
        hub['province']=aliases.get(hub['province'],hub['province'])
        assignments[hub['province']]=hub['id']
    preserve_areas(d,aliases)
    report['premerge_changed_ids']=report['changed_ids']
    report['changed_ids']=sorted((set(report['changed_ids'])|set(merges['groups']))-set(aliases))
    report['states']={p:('France' if p in report['selected_front_ids'] else 'Cleanup') for p in report['changed_ids']}
    report.update(merges=merges,removed_ids=sorted(aliases),counts=dict(land=sum(r[1] not in ('Sea Zone','Ocean') for r in d.rows.values()),total=len(d.rows)),unchanged_map=not report['changed_ids'] and not aliases)
    dump(STAGE/f'maps/{MAP}/province_polygons.json',d.geometry);(STAGE/f'maps/{MAP}/wc_world_map.txt').write_text(d.text(),encoding='utf-8')
    for name,value in d.catalogs.items():dump(STAGE/'data/scenarios'/name,value)
    metadata=load(ROOT/'data/content/wc_connection_types.json');prefix=next(iter(d.rows)).split('-')[0]+'-';updated={k:v for k,v in metadata.items() if not k.startswith(prefix)}
    for key,value in metadata.items():
        if not key.startswith(prefix):continue
        a,b=(aliases.get(p,p) for p in key.split('|'))
        if a!=b and a in d.rows and b in d.rows and b in d.rows[a][5].split(';'):
            key='|'.join(sorted((a,b)));updated[key]='sea' if value=='sea' or updated.get(key)=='sea' else 'land'
    dump(STAGE/'data/content/wc_connection_types.json',updated)
    from tools import build_render_outlines
    old=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:
        if not report['unchanged_map']:report['borders']=build_render_outlines.build(MAP)
    finally:build_render_outlines.ROOT=old
    dump(STAGE/'report.json',report);print(MAP,'finished; merges',len(aliases),report['counts'],flush=True)
if __name__=='__main__':finish() if '--finish' in sys.argv else author()
