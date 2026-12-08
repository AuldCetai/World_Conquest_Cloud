"""Current location/geometry document used by the standalone Tk map editor."""
import json,shutil,tempfile,copy,math
from pathlib import Path
from core.map_data import read_map_records,read_location_properties,read_produced_goods,read_location_environments
from core.location_titles import read_location_titles

class MapDocument:
    def __init__(self,path):
        self.configuration=None;self.configuration_path=None;path=Path(path)
        # The in-game editor receives the active map path. Recover its bundle
        # manifest so merged profiles/catalogs are not replaced by base data.
        if path.suffix.lower()!='.json' and len(path.parents)>2:
            manifest=path.parents[2]/'world_configuration.json'
            if manifest.is_file():
                data=json.loads(manifest.read_text(encoding='utf-8'))
                if (manifest.parent/data.get('map_file','')).resolve()==path.resolve():path=manifest
        if path.suffix.lower()=='.json':
            self.configuration_path=path
            self.configuration=json.loads(path.read_text(encoding='utf-8'))
            if self.configuration.get('schema')!=1:raise ValueError('Unsupported world configuration')
            self.configuration_root=path.parent
            path=(path.parent/self.configuration['map_file']).resolve()
            if not path.is_relative_to(self.configuration_root.resolve()):raise ValueError('Map must be inside configuration')
        self.path=path;self.width,self.height,records=read_map_records(path)
        self.map_id=self.configuration['base_map'] if self.configuration else path.parent.name
        if self.configuration and self.map_id not in ('japan_1400','north_america','world_1400'):raise ValueError('Unknown configuration base map')
        if self.configuration and path.parent.name!=self.map_id:raise ValueError('Configuration map directory must match base map')
        self.source_root=Path(__file__).resolve().parents[1]
        data=(self.configuration_root/'data') if self.configuration else self.source_root/'data'
        self.catalogs={}
        for name in ('regions.json','historical_demographics_1400.json','areas.json','historical_markets.json','province_names.json'):
            catalog=data/'scenarios'/name
            if catalog.exists():self.catalogs[name]=json.loads(catalog.read_text(encoding='utf-8'))
        country_file='wc_japan_clans_1400.json' if self.map_id=='japan_1400' else 'wc_country_tags_1400.json'
        self.country_file=country_file
        self.countries=json.loads((data/'countries'/country_file).read_text(encoding='utf-8-sig'))
        self.rows={}
        for raw in self.path.read_text(encoding='utf-8-sig').splitlines():
            if '|' in raw and not raw.lstrip().startswith((';','#')):
                fields=[v.strip() for v in raw.split('|')];self.rows[fields[0]]=fields
        self.geometry=json.loads(self.path.with_name('province_polygons.json').read_text(encoding='utf-8'))
        self.validate()
    def text(self,rows=None):
        return '\n'.join(['; World Conquest map editor export','[map]',f'width = {self.width}',f'height = {self.height}','[territories]']+[' | '.join(v) for v in (self.rows if rows is None else rows).values()])+'\n'
    def validate(self,rows=None):
        rows=self.rows if rows is None else rows
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'map.txt';p.write_text(self.text(rows),encoding='utf-8')
            read_map_records(p);read_location_properties(p);read_produced_goods(p);read_location_environments(p);read_location_titles(p)
        if set(rows)!=set(self.geometry['polygons']):raise ValueError('Location/geometry IDs differ')
        tags={c['tag'] for c in self.countries['countries']}|{'Neutral'}
        for p,v in rows.items():
            if v[4] not in tags:raise ValueError('Unknown owner tag: '+v[4])
            props=json.loads(v[12]) if len(v)==13 else {}
            if props.get('impassable') and v[5]:raise ValueError('Impassable provinces cannot have connections: '+p)
            for q in filter(None,v[5].split(';')):
                if p not in rows[q][5].split(';'):raise ValueError('Asymmetric connection: '+p+' / '+q)
            if len(v)>=12:
                for field in v[9:12]:
                    if not isinstance(json.loads(field),dict):raise ValueError('Titles must be JSON objects')
    def update(self,name,fields):
        if len(fields) not in (6,7,9,12,13) or fields[0]!=name:raise ValueError('Keep ID unchanged and use a supported location format')
        if any('|' in v or '\n' in v for v in fields):raise ValueError('Fields cannot contain pipes/newlines')
        fields=list(fields)
        if any(h['province']==name for h in self.catalogs.get('historical_markets.json',{}).get('maps',{}).get(self.map_id,[])) and (fields[1] in ('Sea Zone','Ocean') or (len(fields)==13 and any(json.loads(fields[12]).get(k) for k in ('impassable','uninhabited')))):
            raise ValueError('Move the Market centre before making this province uninhabitable')
        if len(fields)==13 and json.loads(fields[12]).get('impassable'):
            if fields[1] in ('Sea Zone','Ocean'):raise ValueError('Impassable land cannot be water')
            if any(c.get('capital_provinces',{}).get(self.map_id)==name for c in self.countries['countries']):raise ValueError('Move this national capital before making it impassable: '+name)
            fields[4]='Neutral';fields[5]='';fields[6]='none';fields[9]='{}';fields[10]='{"tag":"Neutral","since_day":1}';fields[11]='{}'
        candidate={p:v[:] for p,v in self.rows.items()};candidate[name]=list(fields)
        old=set(filter(None,self.rows[name][5].split(';')));new=set(filter(None,fields[5].split(';')))
        if not new<=candidate.keys():raise ValueError('Unknown connection endpoint')
        for q in old|new:
            links=set(filter(None,candidate[q][5].split(';')))
            if q in new:links.add(name)
            else:links.discard(name)
            candidate[q][5]=';'.join(sorted(links))
        self.validate(candidate);self.rows=candidate
    def snapshot(self):
        # Document commands replace whole province parts; vertex arrays are never
        # edited in place. Undo can retain them instead of cloning the full map.
        geometry=dict(self.geometry);geometry['polygons']=dict(self.geometry['polygons'])
        return copy.deepcopy(self.rows),geometry,copy.deepcopy(self.catalogs),copy.deepcopy(self.countries)
    def display_name(self,name):
        return self.catalogs.get('province_names.json',{}).get('maps',{}).get(self.map_id,{}).get(name,name)
    def set_display_name(self,name,value):
        if name not in self.rows or not isinstance(value,str) or not value.strip() or len(value)>100 or any(c in value for c in '\r\n|'):raise ValueError('Enter a display name of1-100 characters without separators')
        self.catalogs.setdefault('province_names.json',dict(schema=1,maps={})).setdefault('maps',{}).setdefault(self.map_id,{})[name]=value.strip()
    def demographics(self,name):
        return copy.deepcopy(self.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(self.map_id,{}).get(name,{}))
    def set_demographics(self,name,cultures,religions):
        if name not in self.rows or self.rows[name][1] in ('Sea Zone','Ocean'):raise ValueError('Select a land province')
        cleaned={}
        for group,values in (('cultures',cultures),('religions',religions)):
            if not isinstance(values,dict) or not values:raise ValueError(group+' must contain at least one percentage')
            if any(not isinstance(k,str) or not k.strip() or k!=k.strip() or type(v) not in (int,float) or not math.isfinite(v) or not 0<v<=100 for k,v in values.items()):raise ValueError(group+': use nonempty names and positive percentages up to100')
            if abs(sum(values.values())-100)>1e-6:raise ValueError(group+' percentages must total100')
            cleaned[group]=dict(values)
        profiles=self.catalogs['historical_demographics_1400.json']['maps'][self.map_id]
        profile=copy.deepcopy(profiles.get(name,{}));profile.update(cleaned);profiles[name]=profile
    def set_culture(self,names,culture):
        """Atomic bulk culture replacement; retain religions and profile metadata."""
        names=set(names);culture=culture.strip() if isinstance(culture,str) else ''
        if not names or not culture or len(culture)>80:raise ValueError('Select land provinces and enter a culture (1-80 characters)')
        if any(p not in self.rows or self.rows[p][1] in ('Sea Zone','Ocean') for p in names):raise ValueError('Culture can only be set on land provinces')
        profiles=self.catalogs['historical_demographics_1400.json']['maps'][self.map_id]
        updates={p:dict(copy.deepcopy(profiles[p]),cultures={culture:100.}) for p in names}
        profiles.update(updates)
    def restore(self,state):
        rows,geometry,catalogs,countries=state
        self.rows=copy.deepcopy(rows);self.geometry=dict(geometry);self.geometry['polygons']=dict(geometry['polygons'])
        self.catalogs=copy.deepcopy(catalogs);self.countries=copy.deepcopy(countries)
    def full_row(self,name):
        row=self.rows[name][:];water=row[1] in ('Sea Zone','Ocean')
        if len(row)==13:return row
        defaults=row[:6]+['none' if water else 'food','Ocean' if water else 'Plains','None' if water else 'Grassland',json.dumps({row[4]:dict(since_day=1,expires_day=None)}) if row[4]!='Neutral' else '{}',json.dumps(dict(tag=row[4],since_day=1)),'{}','{}']
        return row+defaults[len(row):]
    def set_uncolonized(self,names):
        """Clear political titles without removing passable geography or resources.

        Validate the whole selection once; a rejected batch leaves no partial edit.
        Capital assignments must be moved first, just as for impassable land.
        """
        names=set(names)
        if not names<=self.rows.keys():raise ValueError('Unknown selected province')
        capitals={c.get('capital_provinces',{}).get(self.map_id) for c in self.countries['countries']}
        candidate={p:r[:] for p,r in self.rows.items()}
        for name in names:
            row=self.full_row(name)
            if row[1] in ('Sea Zone','Ocean'):raise ValueError('Choose land provinces for uncolonized land')
            if name in capitals:raise ValueError('Move this national capital before making it uncolonized: '+name)
            row[4]='Neutral';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}'
            candidate[name]=row
        self.validate(candidate);self.rows=candidate
    def set_impassable(self,names,value=True):
        state=self.snapshot()
        try:
            for name in names:
                row=self.full_row(name)
                if row[1] in ('Sea Zone','Ocean'):raise ValueError('Choose land provinces for impassable land')
                if value:
                    if any(h['province']==name for h in self.catalogs.get('historical_markets.json',{}).get('maps',{}).get(self.map_id,[])):raise ValueError('Move the Market centre before making this province impassable')
                    if any(c.get('capital_provinces',{}).get(self.map_id)==name for c in self.countries['countries']):raise ValueError('Move this national capital before making it impassable: '+name)
                    row[4]='Neutral';row[5]='';row[6]='none';row[9]='{}';row[10]='{"tag":"Neutral","since_day":1}';row[11]='{}'
                props=json.loads(row[12]);props['impassable']=bool(value);row[12]=json.dumps(props)
                self.update(name,row)
        except Exception:self.restore(state);raise
    def merge(self,names,keep):
        names=set(names)
        hubs=self.catalogs.get('historical_markets.json',{}).get('maps',{}).get(self.map_id,[])
        if sum(h['province'] in names for h in hubs)>1:raise ValueError('Move one of the Market centres before merging their provinces')
        if len(names)<2 or keep not in names:raise ValueError('Select at least two provinces and a retained ID')
        if not names<=self.rows.keys():raise ValueError('Unknown selected province')
        rows={p:self.full_row(p) for p in names}
        kinds={(r[1] in ('Sea Zone','Ocean'),r[4],json.loads(r[10])['tag'],json.loads(r[12]).get('impassable',False)) for r in rows.values()}
        if len(kinds)!=1:raise ValueError('Merge requires same owner/controller and land/water/impassable status')
        from core.geometry_display import land_outline_segments
        territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in self.rows.items()}
        edges=land_outline_segments(self.geometry['polygons'],territories,include_water=True)
        graph={p:set() for p in names}
        for members in edges.values():
            shared=names.intersection(members)
            for p in shared:graph[p].update(shared-{p})
        seen={keep};pending=[keep]
        while pending:
            for q in graph[pending.pop()]-seen:seen.add(q);pending.append(q)
        if seen!=names:raise ValueError('Merge provinces must share connected polygon borders')
        for country in self.countries['countries']:
            capital=country.get('capital_provinces',{}).get(self.map_id)
            if capital in names and capital!=keep:raise ValueError('Retain the capital province ID: '+capital)
        state=self.snapshot()
        try:
            retained=rows[keep];links=set()
            for row in rows.values():links.update(filter(None,row[5].split(';')))
            retained[5]=';'.join(sorted(links-names))
            for index in (9,11):
                titles={}
                for p in sorted(names):titles.update(json.loads(rows[p][index]))
                titles.update(json.loads(rows[keep][index]));retained[index]=json.dumps(titles)
            self.rows[keep]=retained
            self.geometry.pop('render_outlines',None)
            self.geometry.pop('render_borders',None)
            self.geometry['polygons'][keep]=[ring for p in sorted(names) for ring in self.geometry['polygons'][p]]
            for p in names-{keep}:del self.rows[p];del self.geometry['polygons'][p]
            display=self.catalogs.get('province_names.json',{}).get('maps',{}).get(self.map_id,{})
            for p in names-{keep}:display.pop(p,None)
            for row in self.rows.values():
                neighbors=set(filter(None,row[5].split(';')))
                if neighbors&names:neighbors.difference_update(names);neighbors.add(keep)
                neighbors.discard(row[0]);row[5]=';'.join(sorted(neighbors))
            for key in ('water_boundaries','shared_edges'):self.geometry.pop(key,None)
            regions=self.catalogs.get('regions.json',{}).get('maps',{}).get(self.map_id,{})
            retained_region=next((key for key,r in regions.get('regions',{}).items() if keep in r['provinces']),None)
            for key,region in regions.get('regions',{}).items():
                region['provinces']=[p for p in region['provinces'] if p not in names]
                if key==retained_region:region['provinces'].append(keep)
            for key,provinces in regions.get('initial_known_water',{}).items():
                regions['initial_known_water'][key]=sorted({keep if p in names else p for p in provinces})
            profiles=self.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(self.map_id,{})
            def area(p):
                return sum(abs(sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(r,r[1:]+r[:1])))/2 for r in state[1]['polygons'][p])
            weights={p:area(p) for p in names if p in profiles}
            if weights:
                total=sum(weights.values());profile=copy.deepcopy(profiles[keep])
                for category in ('cultures','religions'):
                    values={}
                    for p,w in weights.items():
                        for key,value in profiles[p][category].items():values[key]=values.get(key,0)+value*w/total
                    profile[category]=values
                for p in names:profiles.pop(p,None)
                profiles[keep]=profile
            for hub in self.catalogs.get('historical_markets.json',{}).get('maps',{}).get(self.map_id,[]):
                if hub['province'] in names:hub['province']=keep
            assignments=self.catalogs.get('historical_markets.json',{}).get('assignments',{}).get(self.map_id,{})
            # Retained province wins; otherwise inherit the largest explicit donor.
            donors=[p for p in names if p in assignments]
            if keep not in assignments and donors:assignments[keep]=assignments[max(donors,key=area)]
            for p in names-{keep}:assignments.pop(p,None)
            for hub in hubs:
                if hub['province']==keep:assignments[keep]=hub['id']
            from core.areas import repair_document_areas
            repair_document_areas(self)
            self.validate()
        except Exception:self.restore(state);raise
        return keep
    def export_configuration(self,directory):
        destination=Path(directory).resolve()
        if destination.exists() and any(destination.iterdir()):raise ValueError('Choose an empty configuration directory')
        self.validate()
        if self.catalogs.get('historical_markets.json'):
            from core.editor_memberships import validate_market_catalog
            validate_market_catalog(self)
        from core.intelligence import RegionCatalog
        territories={p:(float(r[2]),float(r[3]),r[1]) for p,r in self.rows.items()}
        regions=self.catalogs['regions.json']['maps'][self.map_id]
        catalog=RegionCatalog(regions,territories)
        if self.catalogs.get('areas.json'):
            from core.areas import AreaCatalog
            AreaCatalog(self.catalogs['areas.json']['maps'][self.map_id],catalog,territories)
        profiles=self.catalogs['historical_demographics_1400.json']['maps'][self.map_id]
        if any(p not in profiles for p,r in self.rows.items() if r[1] not in ('Sea Zone','Ocean')):raise ValueError('Missing land demographics')
        destination.mkdir(parents=True,exist_ok=True)
        source_data=self.configuration_root/'data' if self.configuration else self.source_root/'data'
        shutil.copytree(source_data,destination/'data')
        map_dir=destination/'maps'/self.map_id;map_dir.mkdir(parents=True)
        (map_dir/'wc_world_map.txt').write_text(self.text(),encoding='utf-8')
        (map_dir/'province_polygons.json').write_text(json.dumps(self.geometry,separators=(',',':')),encoding='utf-8')
        for name,payload in self.catalogs.items():(destination/'data/scenarios'/name).write_text(json.dumps(payload),encoding='utf-8')
        (destination/'data/countries'/self.country_file).write_text(json.dumps(self.countries),encoding='utf-8')
        registry=json.loads((source_data/'content/wc_map_registry.json').read_text())
        for entry in registry['maps']:
            for key in ('map_file','background_file'):
                if entry.get(key):entry[key]=str((self.source_root/entry[key]).resolve())
            if entry['id']==self.map_id:
                entry['map_file']=str(map_dir/'wc_world_map.txt');entry['province_count']=len(self.rows)
                entry['land_province_count']=sum(r[1] not in ('Sea Zone','Ocean') for r in self.rows.values())
                entry['ocean_location_count']=sum(r[1]=='Ocean' for r in self.rows.values())
                entry['name']='Configuration: '+destination.name
        (destination/'data/content/wc_map_registry.json').write_text(json.dumps(registry,indent=2),encoding='utf-8')
        manifest=dict(schema=1,name=destination.name,base_map=self.map_id,map_file=f'maps/{self.map_id}/wc_world_map.txt',assets='Uses backgrounds/flags from this game installation',merge_policy='Retained province supplies ID, coordinate, good, terrain, properties; cores/claims union; demographics weighted by area; region follows retained ID')
        path=destination/'world_configuration.json';path.write_text(json.dumps(manifest,indent=2),encoding='utf-8')
        return path
    def export(self,directory):
        destination=Path(directory)
        if destination.resolve()==self.path.parent.resolve():raise ValueError('Export to a new directory; source campaign is protected')
        if destination.exists() and any(destination.iterdir()):raise ValueError('Choose an empty export directory')
        self.validate();destination.mkdir(parents=True,exist_ok=True)
        (destination/'wc_world_map.txt').write_text(self.text(),encoding='utf-8')
        (destination/'province_polygons.json').write_text(json.dumps(self.geometry,separators=(',',':')),encoding='utf-8')
        root=self.path.parents[2]
        extras=('data/scenarios/regions.json','data/scenarios/historical_demographics_1400.json','data/location_environment_audit.json')
        for relative in extras:
            source=root/relative
            if source.is_file():shutil.copy2(source,destination/source.name)
        (destination/'EDITOR_EXPORT.txt').write_text('v129 map export. Geometry and all location fields preserved. Supporting catalogs included for integration; rebuild structural hashes/capital signatures before replacing a built-in campaign.\n',encoding='utf-8')
        return destination
