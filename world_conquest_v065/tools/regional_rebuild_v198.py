"""Offline v198 regional rebuild; staged geometry, resumable mesh/cache work."""
import copy,hashlib,json,math,sys,collections
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from tools.us_states_v186 import MapDocument,geometry,U,Point,parts,projected,author,dump
from tools.regional_rebuild_v187 import SOURCE
from tools.regional_rebuild_v190 import write_shapes,reconnect
from tools.southern_prototype_v185 import remesh_cache
from tools.geographic_borders_v166 import naturalize
from tools.regional_rebuild_v190 import packed
from tools.environment_areas_v197 import coordinates,fit_centres
from core.editor_boundaries import cached_segments
from core.areas import repair_document_areas
from shapely.geometry import shape
from shapely.strtree import STRtree
import shapefile
STAGE=ROOT/'validation_current/regions_v198_candidate';WORK=ROOT/'validation_current/regions_v198_working_candidate'
BALKAN={'Slovenia','Croatia','Bosnia and Herzegovina','Serbia','Kosovo','Montenegro','Albania','North Macedonia','Bulgaria','Greece'}
EAST={'Poland','Czechia','Slovakia','Hungary','Romania','Moldova','Ukraine','Belarus','Lithuania','Latvia','Estonia','Russia'}
CENTRAL={'Mexico','Guatemala','Belize','Honduras','El Salvador','Nicaragua','Costa Rica','Panama'}
COUNTRIES={sr.record.as_dict()['ADMIN']:shape(sr.shape.__geo_interface__) for sr in shapefile.Reader(str(SOURCE)).iterShapeRecords()}

def eligible(row):return row[1] not in ('Sea Zone','Ocean') and not any(json.loads(row[12]).get(k) for k in ('impassable','uninhabited'))

def select(d):
    inventory=json.loads((ROOT/f'validation_current/inventory_v198_{d.map_id}.json').read_text(encoding='utf-8'))['groups']
    coastal=set()
    for members in (cached_segments(d) or {}).values():
        if any(d.rows[p][1] in ('Sea Zone','Ocean') for p in members):coastal.update(p for p in members if eligible(d.rows[p]))
    interior=set(json.loads((ROOT/f'validation_current/alaska_interior_v198_{d.map_id}.json').read_text(encoding='utf-8'))['interior'])
    selected={p:k for p,k in inventory.items() if (k!='Alaska' or p in interior) and not (d.map_id=='north_america' and k=='Iceland')}
    if d.map_id=='world_1400':
        a=projected(d.map_id,COUNTRIES['Austria'])
        for p,r in d.rows.items():
            if not eligible(r):continue
            lon,lat=coordinates(d,r)
            if r[4]!='AUST' and not (7<lon<20 and 44<lat<51):continue
            if p not in selected and (r[4]=='AUST' or geometry(d.geometry['polygons'][p]).intersection(a).area>2):selected[p]='Austria correction'
    return selected

def zones_for(d,selected):
    source={n:geometry(d.geometry['polygons'][n]) for n in selected};zones={};labels={}
    masks={r:U([g for n,g in source.items() if selected[n]==r]) for r in sorted(set(selected.values()))}
    countries={c:projected(d.map_id,g) for c,g in COUNTRIES.items()}
    for region,mask in masks.items():
        print(d.map_id,'Zone start',region,flush=True)
        cp=WORK/f"zones_{d.map_id}_{region.replace(' ','_')}.json";signature=hashlib.sha256(mask.wkb).hexdigest()
        if cp.exists() and json.loads(cp.read_text(encoding='utf-8')).get('signature')==signature:
            from shapely import from_wkb
            local={c:from_wkb(g) for c,g in json.loads(cp.read_text(encoding='utf-8'))['zones'].items()}
        else:
            local={}
            for c,g in countries.items():
                if not g.intersects(mask):continue
                cut=g.intersection(mask)
                if cut.area>1e-7:local[c]=cut
            used=U(list(local.values()));names=sorted(local);tree=STRtree([local[c] for c in names]);additions={c:[] for c in names}
            for piece in parts(mask.difference(used)):
                c=names[int(tree.nearest(piece))];additions[c].append(piece)
            local={c:U([local[c],*additions[c]]) for c in names}
            dump(cp,dict(signature=signature,zones={c:g.wkb_hex for c,g in local.items()}))
        for country,g in local.items():zones[region+'|'+country]=g;labels[region+'|'+country]=(region,country)
        print(d.map_id,'Zone complete',region,len(local),flush=True)
    return source,zones,labels

def austrian_fronts(d,old,zones):
    keys={p:(d.rows[p][4],json.loads(d.rows[p][10])['tag']) for p in old}
    fronts={k:U([g for p,g in old.items() if keys[p]==k]) for k in sorted(set(keys.values()))}
    if d.map_id!='world_1400':return fronts,{}
    mask=U(list(old.values()));modern=projected(d.map_id,COUNTRIES['Austria'])
    admin=json.loads((ROOT/'data/scenarios/references/austria_admin1_v198.geojson').read_text(encoding='utf-8'))
    states={f['properties']['code']:projected(d.map_id,shape(f['geometry'])) for f in admin['features']}
    core=modern.difference(U([states['AT-5'],states['AT-1']])).union(states['IT-BZ']).intersection(mask)
    salt=states['AT-5'].intersection(mask);hung=states['AT-1'].intersection(mask)
    targets={('AUST','AUST'):core,('SALZ','SALZ'):salt,('HUNG','HUNG'):hung}
    # Preserve the recognized non-Austrian fronts outside the corrected core.
    taken=U(list(targets.values()));new={k:g.difference(taken) for k,g in fronts.items() if k!=('AUST','AUST')}
    for k,g in targets.items():new[k]=new.get(k,U([])).union(g)
    remainder=mask.difference(U(list(new.values())))
    for piece in parts(remainder):
        choices=[k for k,g in new.items() if not g.is_empty and k!=('Neutral','Neutral')]
        k=min(choices,key=lambda k:new[k].distance(piece));new[k]=new[k].union(piece)
    seat_repairs=[]
    # A displaced Bavarian-Straubing district previously lay almost wholly in
    # Upper Austria. Retain its tag/capital at its documented seat, not a sliver.
    if ('BSTR','BSTR') in fronts:
        record=next(c for c in d.countries['countries'] if c['tag']=='BSTR');lat,lon=record.get('capital_coordinates',[48.88,12.57]);seat=Point(*__import__('tools.geographic_borders_v166',fromlist=['project']).project(d.map_id,lon,lat))
        germany=projected(d.map_id,COUNTRIES['Germany']).intersection(mask)
        # Generalized documented Kelheim--Dingolfing--Bavarian Forest belt;
        # town guides are not a surveyed feudal boundary. No circular seat mask.
        from shapely.geometry import Polygon
        belt=Polygon([(11.84,48.87),(12.04,48.96),(12.16,49.04),(12.32,49.18),(12.62,49.34),(12.86,49.29),(13.09,49.08),(13.20,48.91),(13.18,48.75),(13.20,48.60),(13.36,48.49),(13.05,48.46),(12.73,48.54),(12.48,48.57),(12.24,48.71),(11.92,48.79)])
        repair=projected(d.map_id,belt.buffer(.035).buffer(-.035)).intersection(germany)
        if repair.area>5:
            k=('BSTR','BSTR');oldbody=new.pop(k,U([]));remainder=oldbody.difference(repair)
            if not remainder.is_empty:
                q=min((q for q in new if q[0]!='Neutral'),key=lambda q:new[q].distance(remainder));new[q]=new[q].union(remainder)
            new={q:g.difference(repair) for q,g in new.items()};new[k]=repair
            capital=record.get('capital_provinces',{}).get(d.map_id)
            if capital in d.rows:d.rows[capital][2:4]=[str(round(seat.x)),str(round(seat.y))]
            seat_repairs.append(dict(tag='BSTR',capital=capital,coordinates=[lon,lat],area=repair.area))
    # Remove sub-pixel neutral remnants at the Austrian registration seam.
    # Preserve the common land footprint, assigning each to a touching polity.
    neutral=('Neutral','Neutral');precision_repairs=[]
    if neutral in new:
        for piece in list(parts(new[neutral])):
            if piece.area>=3 or modern.distance(piece)>2:continue
            choices=[k for k,g in new.items() if k!=neutral and g.boundary is not None and piece.boundary is not None and g.boundary.intersection(piece.boundary).length>1e-7]
            if choices:
                k=max(choices,key=lambda k:new[k].boundary.intersection(piece.boundary).length);new[neutral]=new[neutral].difference(piece);new[k]=new[k].union(piece);precision_repairs.append(dict(target=k,area=piece.area))
    new={k:U(parts(g)) for k,g in new.items() if g.area>1e-7}
    assert U(list(new.values())).symmetric_difference(mask).area<1e-5
    return new,dict(precision_repairs=precision_repairs,core_area=core.area,salzburg_area=salt.area,burgenland_area=hung.area,seat_repairs=seat_repairs,policy='Single AUST Habsburg abstraction: modern Alpine core minus Salzburg/Burgenland, plus South Tyrol. Feudal subdivisions generalized; existing other fronts outside correction retained.',sources=['https://www.historisches-lexikon-bayerns.de/Lexikon/Artikel_45585','https://www.habsburger.net/en/chapter/fraternal-strife-and-territorial-partitioning','https://www.salzburgmuseum.at/fileadmin/Salzburg_Museum/Sonderausstellungen/ARS_SACRA_-_Mittelalter/Zeitschiene_MA.pdf'])

def polygonal(g):return U([p for p in parts(g) if p.area>1e-9])

def clean_zones(zones,fronts):
    zones={k:polygonal(g) for k,g in zones.items()};repairs=[]
    for _ in range(3):
        changed=False
        for key,front in fronts.items():
            for zone in list(zones):
                g=polygonal(zones[zone].intersection(front))
                if g.area<1e-7:continue
                from tools.us_states_v186 import anchor
                try:anchor(g);has_location=True
                except ValueError:has_location=False
                if g.area>=3 and not g.buffer(-.15).is_empty and has_location:continue
                choices=[z for z in zones if z!=zone and zones[z].intersection(front).area>max(3,g.area) and zones[z].boundary is not None and g.boundary is not None and zones[z].boundary.intersection(g.boundary).length>1e-7]
                if not choices:
                    candidates=[z for z in zones if z!=zone and zones[z].intersection(front).area>max(3,g.area)]
                    same=[z for z in candidates if z.split('|')[0]==zone.split('|')[0]]
                    if not candidates:continue
                    target=min(same or candidates,key=lambda z:zones[z].intersection(front).distance(g))
                else:target=max(choices,key=lambda z:zones[z].boundary.intersection(g.boundary).length)
                zones[zone]=polygonal(zones[zone].difference(g));zones[target]=polygonal(zones[target].union(g));repairs.append(dict(front=key,source=zone,target=target,area=g.area));changed=True
        if not changed:break
    return {k:g for k,g in zones.items() if g.area>1e-7},repairs

def budget(d,selected,old,zones,labels,fronts):
    before=collections.Counter(selected.values());targets=dict(before)
    for region,ratio in [('Germany',.25),('Balkans',.25),('Central America',.5)]:
        if region in targets:targets[region]+=math.floor(before[region]*ratio)
    if 'Iceland' in targets:targets['Iceland']=4
    groups={};country_counts=collections.Counter()
    for state,z in zones.items():
        for key,f in fronts.items():
            g=z.intersection(f)
            if g.area<=1e-7:continue
            weight=sum(1 for p in old if (d.rows[p][4],json.loads(d.rows[p][10])['tag'])==key and z.covers(Point(*map(int,d.rows[p][2:4]))))
            groups[(state,key)]=dict(area=g.area,weight=max(.1,weight),count=1)
            country=labels[state][1];country_counts['Germany' if country=='Germany' else 'Balkans' if country in BALKAN else 'Central America' if country in CENTRAL else 'other']+=1
    caps={'Germany':math.floor(54*1.25),'Balkans':math.floor(53*1.25),'Central America':math.floor((51 if d.map_id=='world_1400' else 65)*1.5)} if d.map_id=='world_1400' else {'Central America':math.floor(65*1.5)}
    for region,target in targets.items():
        local=[k for k in groups if labels[k[0]][0]==region]
        if region=='Austria correction':target=targets[region]=max(target,len(local))
        if sum(groups[k]['count'] for k in local)>target:raise ValueError(('Historical/modern intersections exceed budget',region,target,len(local)))
        while sum(groups[k]['count'] for k in local)<target:
            choices=[]
            for k in local:
                country=labels[k[0]][1];category='Germany' if country=='Germany' else 'Balkans' if country in BALKAN else 'Central America' if country in CENTRAL else 'other'
                if category in caps and country_counts[category]>=caps[category]:continue
                if groups[k]['area']/(groups[k]['count']+1)<4:continue
                choices.append((k,category))
            if not choices:break
            k,cat=max(choices,key=lambda pair:(groups[pair[0]]['weight']/(groups[pair[0]]['count']+1),groups[pair[0]]['area']/(groups[pair[0]]['count']+1)))
            groups[k]['count']+=1;country_counts[cat]+=1
    return {k:g['count'] for k,g in groups.items()},dict(before=dict(before),targets=targets,actual={region:sum(g['count'] for k,g in groups.items() if labels[k[0]][0]==region) for region in targets},modern_country_budgets=dict(country_counts),caps=caps)

def export(d,report,folder):
    out=folder/'maps'/d.map_id;dump(out/'province_polygons.json',d.geometry);(out/'wc_world_map.txt').write_text(d.text(),encoding='utf-8')
    for name,data in d.catalogs.items():dump(folder/'data/scenarios'/name,data)
    dump(folder/'data/countries'/d.country_file,d.countries);dump(folder/f'{d.map_id}_report.json',report)

def stage():
    reports=[];shared=None;countries=None;meta=json.loads((ROOT/'data/content/wc_connection_types.json').read_text(encoding='utf-8'))
    for mid in ('world_1400','north_america'):
        done=STAGE/f'{mid}_report.json'
        source=MapDocument(ROOT/f'maps/{mid}/wc_world_map.txt');source_geometry=dict(source.geometry,polygons=dict(source.geometry['polygons']));source_rows=copy.deepcopy(source.rows)
        if done.exists():
            d=MapDocument(STAGE/f'maps/{mid}/wc_world_map.txt');report=json.loads(done.read_text(encoding='utf-8'));d.catalogs={name:json.loads((STAGE/'data/scenarios'/name).read_text(encoding='utf-8')) for name in source.catalogs};d.countries=json.loads((STAGE/'data/countries'/d.country_file).read_text(encoding='utf-8'))
        else:
            checkpoint=WORK/f'{mid}_report.json'
            if checkpoint.exists():
                d=MapDocument(WORK/f'maps/{mid}/wc_world_map.txt');report=json.loads(checkpoint.read_text(encoding='utf-8'));d.catalogs={name:json.loads((WORK/'data/scenarios'/name).read_text(encoding='utf-8')) for name in source.catalogs};d.countries=json.loads((WORK/'data/countries'/d.country_file).read_text(encoding='utf-8'))
            else:
                d=source
                if shared is not None:d.catalogs=copy.deepcopy(shared);d.countries=copy.deepcopy(countries)
                prepared=WORK/f'{mid}_prepared.json'
                if prepared.exists():
                    from shapely import from_wkb
                    prep=json.loads(prepared.read_text(encoding='utf-8'));selected=prep['selected'];old={k:from_wkb(v) for k,v in prep['old'].items()};zones={k:from_wkb(v) for k,v in prep['zones'].items()};labels=prep['labels']
                else:
                    selected=select(d);print(mid,'Selected',collections.Counter(selected.values()),flush=True)
                    old,zones,labels=zones_for(d,selected);print(mid,'Modern guide zones',len(zones),flush=True)
                    dump(prepared,dict(selected=selected,old={k:v.wkb_hex for k,v in old.items()},zones={k:v.wkb_hex for k,v in zones.items()},labels=labels))
                fronts,austria=austrian_fronts(d,old,zones);print(mid,'Historical fronts',len(fronts),flush=True)
                zones,slivers=clean_zones(zones,fronts);counts,plan=budget(d,selected,old,zones,labels,fronts)
                print(mid,'Plan',plan,flush=True)
                report=author(d,(set(selected),zones),prefix='Regional198',finalize_cache=False,integer_seeds=True,group_counts=counts,front_shapes=fronts,maximum_curve=.35,partition_directory=WORK/mid/'partitions',allow_reduce_groups=True)
                report.update(regional_selection=selected,plan=plan,modern_zones=labels,austria=austria,registration_sliver_repairs=slivers,source_baseline='v197')
                features=json.loads((ROOT/'data/scenarios/geographic_border_guides.json').read_text(encoding='utf-8'))['features']
                changed=set(report['changed_ids']);report['geographic_fits']=naturalize(d,features,limit=220,excluded=set(d.rows)-changed,pair_filter=lambda a,b:report['states'].get(a)==report['states'].get(b) and d.rows[a][4]==d.rows[b][4],pack=packed)
                # Purge obsolete ordinary contacts after whole-region rebuilding;
                # preserve explicit sea/corridor links and all original water IDs.
                ss={p:geometry(rs) for p,rs in d.geometry['polygons'].items() if d.rows[p][1] not in ('Sea Zone','Ocean')}
                mapped_meta={report['mapped_edges'].get(k,k):v for k,v in meta.items()}
                for p in changed:
                    for q in list(filter(None,d.rows[p][5].split(';'))):
                        if q not in ss or '|'.join(sorted((p,q))) in mapped_meta or any(json.loads(d.rows[k][12]).get('uninhabited') for k in (p,q)):continue
                        if ss[p].boundary.intersection(ss[q].boundary).length<=.001:
                            d.rows[p][5]=';'.join(x for x in d.rows[p][5].split(';') if x!=q);d.rows[q][5]=';'.join(x for x in d.rows[q][5].split(';') if x!=p)
                oldshapes={p:geometry(rs) for p,rs in source_geometry['polygons'].items() if source_rows[p][1] not in ('Sea Zone','Ocean')}
                report['restored_island_links'].update(reconnect(d,ss,source_rows,oldshapes,changed))
                # Areas/market seeds and hand memberships follow surviving/new IDs.
                report['original_ids']=sorted(selected)
                overrides=d.catalogs['historical_markets.json'].setdefault('assignments',{}).setdefault(mid,{})
                for p in list(overrides):
                    if p not in d.rows:
                        replacements=[n for n,parents in report['overlap_areas'].items() if p in parents]
                        if replacements:overrides[max(replacements,key=lambda n:report['overlap_areas'][n][p])]=overrides[p]
                        overrides.pop(p)
                for hub in d.catalogs['historical_markets.json']['maps'][mid]:
                    if hub['province'] not in d.rows and hub.get('placement')=='manually moved in editor':
                        old=hub['province'];replacements=[n for n,parents in report['overlap_areas'].items() if old in parents]
                        if replacements:hub['province']=max(replacements,key=lambda n:report['overlap_areas'][n][old])
                fit_centres(d,d.catalogs['historical_markets.json']['maps'][mid]);repair_document_areas(d)
                export(d,report,WORK);print(mid,'Geometry checkpoint',flush=True)
            if d.geometry['land_raster_cache'].get('authoring_release')!='v198':
                new={p:geometry(d.geometry['polygons'][p]) for p in report['changed_ids']}
                d.geometry['land_raster_cache']=remesh_cache(source_geometry,d.geometry,set(report['original_ids']),new,diagnostics=WORK/mid/'fill');d.geometry['land_raster_cache']['authoring_release']='v198'
                from tools.compact_land_fills_v195 import compact
                compacts=0
                for p in new:
                    rings,audit=compact(d.geometry['land_raster_cache']['polygons'][p]);d.geometry['land_raster_cache']['polygons'][p]=rings;compacts+=audit['changed']
                report['compacted_fills']=compacts;export(d,report,WORK)
            d.validate();export(d,report,STAGE)
        reports.append(report);shared=d.catalogs;countries=d.countries
        meta={report['mapped_edges'].get(k,k):v for k,v in meta.items()};meta.update(report['restored_island_links'])
    valid=set()
    for mid in ('world_1400','north_america','japan_1400'):
        d=MapDocument((STAGE if mid!='japan_1400' else ROOT)/f'maps/{mid}/wc_world_map.txt');valid.update('|'.join(sorted((p,q))) for p,r in d.rows.items() for q in filter(None,r[5].split(';')))
    dump(STAGE/'data/content/wc_connection_types.json',{k:v for k,v in meta.items() if k in valid})
    from tools import build_render_outlines
    prior=build_render_outlines.ROOT;build_render_outlines.ROOT=STAGE
    try:
        for rec in reports:rec['borders']=build_render_outlines.build(rec['map'])
    finally:build_render_outlines.ROOT=prior
    dump(STAGE/'report.json',dict(release='v198',maps=reports));print('CANDIDATE COMPLETE',flush=True)
if __name__=='__main__':
    import os
    (ROOT.parent/'research_v198/authoring.pid').write_text(str(os.getpid()))
    stage()
