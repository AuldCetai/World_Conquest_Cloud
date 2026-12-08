"""Independent v111 water topology and v110 preservation audit (offline)."""
import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--vendor',type=Path,required=True)
    parser.add_argument('--baseline-zip',type=Path,required=True)
    args=parser.parse_args();sys.path.insert(0,str(args.vendor.resolve()))
    from shapely.geometry import Polygon, box
    from shapely.ops import unary_union
    from shapely.strtree import STRtree
    root=Path(__file__).resolve().parents[1];sys.path.insert(0,str(root))
    from core.map_data import read_map_records
    archive=zipfile.ZipFile(args.baseline_zip);prefix=archive.namelist()[0].split('/')[0]+'/'
    report={'release':'v111','frozen_files':0,'unchanged_assets':0,'maps':{}}
    for name in archive.namelist():
        relative=name[len(prefix):]
        if relative.startswith(('maps/world_1400/','maps/europe_1400/','maps/north_america/','assets/')) and not name.endswith('/'):
            assert archive.read(name)==(root/relative).read_bytes(),relative
            report['unchanged_assets' if relative.startswith('assets/') else 'frozen_files']+=1
    old_regions=json.loads(archive.read(prefix+'data/scenarios/regions.json'))
    regions=json.loads((root/'data/scenarios/regions.json').read_text())
    geography=json.loads((root/'data/scenarios/geography_changes_v111.json').read_text())
    for scenario in ('world_1400','europe_1400','north_america'):
        assert old_regions['maps'][scenario]==regions['maps'][scenario]
    for scenario in ('world_1401_1350','japan_1400'):
        relative=f'maps/{scenario}/province_polygons.json'
        data=json.loads((root/relative).read_text());old=json.loads(archive.read(prefix+relative))
        rows=read_map_records(root/f'maps/{scenario}/wc_world_map.txt')[2]
        land={r[0] for r in rows if r[1] not in ('Sea Zone','Ocean')}
        clipped=set(geography['clipped_provinces']) if scenario=='world_1401_1350' else set()
        removed=set(geography['removed_provinces']) if scenario=='world_1401_1350' else set()
        assert not land&removed
        for p in land-clipped:assert data['polygons'][p]==old['polygons'][p],p
        if scenario=='world_1401_1350':
            omission=json.loads((root/'data/scenarios/background_exclusions.json').read_text())['maps'][scenario][0]
            australia=unary_union([Polygon(r).buffer(0) for r in omission['polygons']])
            for p in land:
                assert unary_union([Polygon(r).buffer(0) for r in data['polygons'][p]]).intersection(australia).area<1e-6,p
        # Preserve every land field, including goods, terrain and vegetation.
        old_fields={}
        for line in archive.read(prefix+f'maps/{scenario}/wc_world_map.txt').decode('utf-8-sig').splitlines():
            if '|' in line and not line.lstrip().startswith((';','#')):
                fields=[v.strip() for v in line.split('|')]
                if fields[0] in land:old_fields[fields[0]]=fields
        now_fields={}
        for line in (root/f'maps/{scenario}/wc_world_map.txt').read_text().splitlines():
            if '|' in line and not line.lstrip().startswith((';','#')):
                fields=[v.strip() for v in line.split('|')]
                if fields[0] in land:now_fields[fields[0]]=fields
        for p in land:
            for index in (0,1,2,3,4,6,7,8):assert old_fields[p][index]==now_fields[p][index],(p,index)
            allowed={b if a==p else a for a,b in geography.get('replacement_crossings',[]) if p in (a,b)} if scenario=='world_1401_1350' else set()
            assert set(old_fields[p][5].split(';'))&land==(set(now_fields[p][5].split(';'))&land)-allowed,p
        shapes=[];max_fill_error=0
        for p,boundaries in data['water_boundaries'].items():
            true=Polygon(boundaries[0],boundaries[1:])
            fill=unary_union([Polygon(r) for r in data['polygons'][p]])
            assert true.is_valid and true.geom_type=='Polygon' and not true.is_empty,p
            error=true.symmetric_difference(fill).area
            max_fill_error=max(max_fill_error,error)
            assert error<1e-6,(p,error)
            shapes.append(true)
        tree=STRtree(shapes);max_overlap=0
        for i,shape in enumerate(shapes):
            for j in tree.query(shape):
                j=int(j)
                if j<=i:continue
                overlap=shape.intersection(shapes[j]).area
                max_overlap=max(max_overlap,overlap)
                assert overlap<1e-6,(i,j,overlap)
        report['maps'][scenario]=dict(land_polygons_unchanged=len(land-clipped),authorized_clipped_provinces=sorted(clipped),authorized_removed_provinces=len(removed),land_fields_unchanged=len(land),connected_water_locations=len(shapes),maximum_fill_boundary_error=max_fill_error,maximum_water_overlap=max_overlap)
        print(scenario,report['maps'][scenario],flush=True)
    (root/'validation_current/water_audit_v111.json').write_text(json.dumps(report,indent=2),encoding='utf-8')


if __name__=='__main__':main()
