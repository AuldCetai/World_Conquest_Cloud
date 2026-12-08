"""Transactional editor subdivision; Shapely is loaded only for authoring."""
import copy,json,math,re

def add_tag(document,tag,name,color,capital,primary_culture='Unknown'):
    if not re.fullmatch(r'[A-Z0-9]{4}',tag):raise ValueError('Tag must contain exactly four uppercase letters or digits')
    if any(c['tag']==tag for c in document.countries['countries']):raise ValueError('Tag already exists')
    if not name.strip() or any(c in name for c in '\r\n|'):raise ValueError('Enter a country name')
    if not re.fullmatch(r'#[0-9a-fA-F]{6}',color):raise ValueError('Color must be #RRGGBB')
    if capital not in document.rows:raise ValueError('Select a capital province')
    row=document.full_row(capital)
    if row[1] in ('Sea Zone','Ocean') or json.loads(row[12]).get('impassable'):raise ValueError('Capital must be passable land')
    if any(c.get('capital_provinces',{}).get(document.map_id)==capital for c in document.countries['countries']):raise ValueError('Province is already a national capital')
    state=document.snapshot()
    try:
        capitals={m:None for m in ('world_1400','world_1401_1350','japan_1400','north_america')};capitals[document.map_id]=capital
        document.countries['countries'].append(dict(tag=tag,name=name.strip(),color=color,primary_culture=primary_culture.strip() or 'Unknown',continent=row[1],starting_ruler='Unknown',capital_name=capital,capital_province=capital,capital_provinces=capitals,nomadic=False,historical_context='Custom editor tag; flag uses unknown fallback unless an asset is installed.'))
        if document.map_id=='japan_1400':document.countries['countries'][-1]['scenario_only']=['japan_1400']
        row[4]=tag;row[10]=json.dumps(dict(tag=tag,since_day=1));cores=json.loads(row[9]);cores[tag]=dict(since_day=1,expires_day=None);row[9]=json.dumps(cores)
        document.update(capital,row)
    except Exception:document.restore(state);raise
    return tag

def divide(document,name,new_id,points=None):
    if name not in document.rows:raise ValueError('Select a province')
    if not new_id.strip() or new_id!=new_id.strip() or any(c in new_id for c in '|;\r\n') or new_id in document.rows:raise ValueError('Enter a unique province ID without separators')
    # Editor-only dependency, also used by existing geography tools.
    from tools.australia_testing import geometry_tools,parts
    try:Polygon,_,union=geometry_tools()
    except ImportError as error:raise ValueError('Province division needs Shapely. Run Setup_New_Renderer.bat first.') from error
    from shapely.geometry import LineString,Point
    from shapely.ops import split
    from tools.round_merged_corners_v158 import encode
    from tools.consolidate_boundaries_v158 import contained_centre
    source=union([Polygon(r) for r in document.geometry['polygons'][name]])
    if not source.is_valid:raise ValueError('Repair invalid source polygon before dividing')
    if points is None:
        a,b,c,d=source.bounds;pad=max(c-a,d-b)+1
        points=[((a+c)/2,b-pad),((a+c)/2,d+pad)] if c-a>=d-b else [(a-pad,(b+d)/2),(c+pad,(b+d)/2)]
    if len(points)<2 or any(not math.isfinite(float(v)) for p in points for v in p):raise ValueError('Draw a border with at least two finite points')
    line=LineString(points)
    if not line.is_simple:raise ValueError('Border cannot cross itself')
    result=parts(split(source,line))
    original_parts=parts(source)
    # One physical component must split into exactly two. Detached islands stay
    # with the original ID, rather than accidentally becoming a new province.
    cut=[p for p in original_parts if len(parts(split(p,line)))==2]
    if len(cut)!=1 or len(result)!=len(original_parts)+1:raise ValueError('Border must cross one province component exactly once; start and end outside it')
    pieces=parts(split(cut[0],line));old_point=Point(*map(float,document.rows[name][2:4]))
    pieces.sort(key=lambda p:(p.covers(old_point),p.area),reverse=True)
    retained=union([pieces[0],* [p for p in original_parts if not p.equals(cut[0])]])
    created=pieces[1]
    if min(retained.area,created.area)<max(1e-8,source.area*.001):raise ValueError('Cut creates a negligible sliver')
    if retained.union(created).symmetric_difference(source).area>max(1e-7,source.area*1e-10):raise ValueError('Cut changed province coverage')
    state=document.snapshot()
    try:
        row=document.full_row(name);new=row[:];new[0]=new_id
        for key,shape,target in ((name,retained,row),(new_id,created,new)):
            target[2:4]=contained_centre(shape,row[1],row[2:4] if key==name else ['-1','-1'])
            document.geometry['polygons'][key]=encode(shape)
        # Preserve legal/sea graph edges, assigning each existing edge only to
        # touching children. Non-geometric links stay with the nearest child.
        impassable=json.loads(row[12]).get('impassable',False)
        links={name:set() if impassable else {new_id},new_id:set() if impassable else {name}}
        for q in filter(None,row[5].split(';')):
            other=union([Polygon(r) for r in document.geometry['polygons'][q]])
            shapes={name:retained,new_id:created}
            touching=[p for p,s in shapes.items() if s.boundary.intersection(other.boundary).length>1e-7]
            if not touching:touching=[min(shapes,key=lambda p:shapes[p].distance(other))]
            neighbor=document.full_row(q);edges=set(filter(None,neighbor[5].split(';')));edges.discard(name);edges.update(touching);neighbor[5]=';'.join(sorted(edges));document.rows[q]=neighbor
            for p in touching:links[p].add(q)
        row[5]=';'.join(sorted(links[name]));new[5]=';'.join(sorted(links[new_id]));document.rows[name]=row;document.rows[new_id]=new
        for k in ('render_outlines','render_borders','water_boundaries','shared_edges'):document.geometry.pop(k,None)
        regions=document.catalogs.get('regions.json',{}).get('maps',{}).get(document.map_id,{})
        for region in regions.get('regions',{}).values():
            if name in region['provinces']:region['provinces'].append(new_id)
        for names in regions.get('initial_known_water',{}).values():
            if name in names:names.append(new_id)
        profiles=document.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(document.map_id,{})
        if name in profiles:profiles[new_id]=copy.deepcopy(profiles[name])
        assignments=document.catalogs.get('historical_markets.json',{}).get('assignments',{}).get(document.map_id,{})
        if name in assignments:assignments[new_id]=assignments[name]
        document.set_display_name(new_id,document.display_name(name)+' District '+new_id.rsplit('-',1)[-1])
        from core.areas import repair_document_areas
        repair_document_areas(document)
        document.validate()
    except Exception:document.restore(state);raise
    return new_id
