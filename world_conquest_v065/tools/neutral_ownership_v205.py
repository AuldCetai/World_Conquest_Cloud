"""One-time, explicit starting-ownership authoring; never used by simulation.

Run with --apply against v204. No nearest-tag, ethnic-range or tribute heuristic.
The report retains every replaced row and hashes the untouched data.
"""
import argparse
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from core.map_editor_document import MapDocument

MAP = 'maps/world_1400/wc_world_map.txt'
SOURCES = {
    'tibet': 'https://texts.mandala.library.virginia.edu/node/48396',
    'gond': 'https://whc.unesco.org/en/tentativelists/6735/',
    'chutia': 'https://journals.sagepub.com/doi/abs/10.1177/0019464619894134',
    'kumaon': 'https://champawat.nic.in/history/',
    'minangkabau': 'https://www.cambridge.org/core/books/a-view-from-the-highlands/1298F2029147F3F46889D2E62FB5AB56',
    'yunnan': 'https://escholarship.org/uc/item/69q75161',
    'hainan': 'https://www.hainanmuseum.org/hnbwgcms/info/597',
    'hexi': 'https://whc.unesco.org/document/162535',
    'gampola': 'https://www.cambridge.org/core/journals/itinerario/article/circles-of-kings-and-right-of-the-port-maritime-violence-and-the-galactic-polity-in-14th-century-sri-lanka/855D4B5B8B8CA576B68262E6F51C00E3',
}
# Lists are reviewed existing province IDs, not runtime geographical queries.
GROUPS = [
    ('TIBT', 'tibet', ['World1400 District 0339', 'World1400 District 0081',
                     'Organic188 world_1400 India 125', 'World1400 District 0047'],
     'Central Tibetan Phagmodrupa administration established by 1354; limited U/Tsang representation, not all Tibet or a Ming tributary claim.'),
    ('GOND', 'gond', ['Organic188 world_1400 India 128', 'World1400 District 0369'],
     'Garha-Mandla local Mandla/Jabalpur core. Do not apply the much larger sixteenth-century Gondwana extent.'),
    ('CHUT', 'chutia', ['Province 1401-0797'],
     'Fourteenth-century Sadiya polity, one coarse seat province only. Early royal chronology and outer frontiers remain uncertain.'),
    ('KUMA', 'kumaon', ['Province 1401-0703'],
     'Chand court at Champawat/Kali Kumaon; one coarse seat province, not later control of all Kumaon.'),
    ('PAGA', 'minangkabau', ['Province 1401-1067'],
     'Tanah Datar highland polity following Adityawarman (c1347-1375). Pagaruyung is the conventional later name; continuity and exact c1400 court are uncertain.'),
    ('MING', 'yunnan', ['Province 1401-0849', 'World1400 District 0075', 'World1400 District 0379'],
     'Dali/central Yunnan after the 1381-1382 Ming conquest. Existing Mong Mao/Cheli holdings and Tibetan frontier remain untouched; mixed native administration is abstracted.'),
    ('MING', 'hainan', ['World1400 District 0668', 'World1400 District 0061'],
     'Qiongzhou prefecture under Ming administration from 1369. These two coarse island provinces also include Li hinterlands with limited direct administration.'),
    ('MING', 'hexi', ['World1400 District 1507', 'World1400 District 1296',
                     'World1400 District 1138', 'World1400 District 1873', 'Province 1401-0663'],
     'Hexi garrison corridor east from Jiayuguan (built 1372), approximately represented by existing cells. No assignment west into Xinjiang or north into Mongolia.'),
    ('GAMP', 'gampola', ['Province 1401-1015'],
     'Southern Sinhala court territory associated with the late-fourteenth-century Gampola political system. Competing court dependencies are abstracted; northern neutral Vanni territory stays neutral.'),
]
NEW_TAGS = [
    ('TIBT', 'Phagmodrupa polity', 'Phagmodrupa', 'Tibetan', 'Nedong',
     'World1400 District 0339', 91.77, 29.23, '#9d6d4d', 'tibet',
     'Nedong itself is inside an existing impassable polygon. Uses a nearby central Tibetan province as a gameplay capital proxy; the marker is not an exact historical town coordinate.'),
    ('GOND', 'Garha-Mandla kingdom', 'Garha-Mandla', 'Gondi', 'Garha-Mandla',
     'Organic188 world_1400 India 128', 80.37, 22.60, '#7b9855', 'gond',
     'Approximate Mandla district seat, not the seventeenth-century Ramnagar court. The UNESCO tentative-list nomination supports the kingdom chronology, not exact 1400 frontiers.'),
    ('CHUT', 'Chutia kingdom', 'Chutia', 'Chutia', 'Sadiya',
     'Province 1401-0797', 95.67, 27.83, '#c18c46', 'chutia',
     'Sadiya polity is supported by late-fourteenth/early-fifteenth-century evidence. No legendary foundation date, invented ruler or later maximal extent is imposed.'),
    ('KUMA', 'Chand kingdom of Kali Kumaon', 'Kumaon', 'Kumaoni', 'Champawat',
     'Province 1401-0703', 80.09, 29.34, '#a176a6', 'kumaon',
     'Small Champawat-centred Chand polity. Early foundation traditions and expansion chronology are uncertain; one existing coarse province represents the local jurisdiction.'),
    ('PAGA', 'Minangkabau highland polity', 'Minangkabau', 'Minangkabau', 'Tanah Datar',
     'Province 1401-1067', 100.60, -0.45, '#b89541', 'minangkabau',
     'Highland polity attested through Adityawarman-era archaeology. Uses a regional seat proxy; later Islamic Pagaruyung institutions and modern West Sumatra borders are not projected backwards.'),
]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def frozen_siberia(province, row, north_asia):
    # Freeze the entire existing North Asia region, plus a conservative envelope
    # catching Siberian/Far Eastern Russian locations classified in other regions.
    longitude = float(row[2]) * .12 - 180
    latitude = 90 - (float(row[3]) + 73) / 9
    return province in north_asia or (longitude >= 60 and latitude >= 48)


def apply_assignment(province, row, tag, north_asia):
    if row[4] != 'Neutral':
        raise ValueError('Refusing to replace an existing owner: ' + province)
    properties = json.loads(row[12])
    if row[1] in ('Sea Zone', 'Ocean') or any(properties.get(k) for k in ('impassable', 'uninhabited')):
        raise ValueError('Refusing water or protected land: ' + province)
    if frozen_siberia(province, row, north_asia):
        raise ValueError('Siberia is excluded: ' + province)
    result = list(row)
    result[4] = tag
    cores = json.loads(row[9])
    cores.setdefault(tag, dict(since_day=1, expires_day=None))
    result[9] = json.dumps(cores, ensure_ascii=False)
    result[10] = json.dumps(dict(tag=tag, since_day=1))
    return result


def main(*, release='v205', groups=GROUPS, sources=SOURCES, new_tags=NEW_TAGS,
         scope='Incremental Asia starting-ownership pass; not a global historical certification.',
         deferred=None, tag_details=None):
    parser = argparse.ArgumentParser(description='Explicit guarded ownership authoring for ' + release)
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if not args.apply:
        print(json.dumps(dict(groups=groups, new_tags=[t[0] for t in new_tags]), indent=2))
        return
    from PIL import Image, ImageDraw
    document = MapDocument(ROOT / MAP)
    map_bytes = (ROOT / MAP).read_bytes()
    countries_path = ROOT / 'data/countries/wc_country_tags_1400.json'
    countries = json.loads(countries_path.read_text(encoding='utf-8'))
    original_countries_hash = hashlib.sha256(json.dumps(countries['countries'], sort_keys=True).encode()).hexdigest()
    known = {c['tag'] for c in countries['countries']}
    regions = json.loads((ROOT / 'data/scenarios/regions.json').read_text(encoding='utf-8'))
    north_asia = set(regions['maps']['world_1400']['regions']['North Asia']['provinces'])
    entries = []
    selected = set()
    for tag, source, provinces, reason in groups:
        for province in provinces:
            if province in selected:
                raise ValueError('Duplicate assignment: ' + province)
            selected.add(province)
            before = document.full_row(province)
            after = apply_assignment(province, before, tag, north_asia)
            document.rows[province] = after
            entries.append(dict(province=province, tag=tag, source=source, rationale=reason, before_row=before))
    new_records = []
    for tag, name, short, culture, seat, province, lon, lat, color, source, caveat in new_tags:
        if tag in known:
            raise ValueError('Tag already exists: ' + tag)
        assert document.rows[province][4] == tag
        record = dict(tag=tag, name=name, short_name=short, primary_culture=culture,
                      starting_ruler='Unknown', capital_name=seat, capital_province=province,
                      capital_provinces={'world_1400': province}, continent='Asia', color=color,
                      scenario_only=['world_1400'], nomadic=False,
                      historical_context=caveat, historical_sources=[sources[source]])
        record.update((tag_details or {}).get(tag, {}))
        countries['countries'].append(record)
        known.add(tag)
        new_records.append(dict(record=record, longitude=lon, latitude=lat))
    document.countries = countries
    document.validate()  # Validate all candidate data before writing.
    flags_path = ROOT / 'data/content/wc_flag_assets.json'
    flags = json.loads(flags_path.read_text(encoding='utf-8'))
    for item in new_records:
        record = item['record']; tag = record['tag']
        image = Image.new('RGB', (384, 256), record['color'])
        draw = ImageDraw.Draw(image)
        draw.rectangle((18, 18, 365, 237), outline='#e8dfbf', width=10)
        draw.regular_polygon((192, 128, 75), 4, rotation=45, fill='#e8dfbf')
        draw.text((192, 128), tag, anchor='mm', fill='#24292f', font_size=37)
        path = ROOT / f'assets/flags/countries/{tag}.png'
        if path.exists():
            raise ValueError('Flag already exists: ' + tag)
        image.save(path)
        flags['countries'][tag] = dict(file=path.name, sha256=sha(path),
            notes='Gameplay placeholder banner; not authenticated historical heraldry.')
    # Preserve original headers, comments, line endings and untouched row bytes.
    before_lines = map_bytes.decode('utf-8').splitlines(keepends=True)
    unchanged = []
    output = []
    for line in before_lines:
        province = line.split('|', 1)[0].strip() if '|' in line else None
        if province in selected:
            end = '\r\n' if line.endswith('\r\n') else '\n' if line.endswith('\n') else ''
            output.append(' | '.join(document.rows[province]) + end)
        else:
            output.append(line)
            unchanged.append(line)
    report = dict(release=release, map_id='world_1400', scope=scope,
        sources=sources, entries=entries, new_tags=new_records,
        counts=dict(Counter(e['tag'] for e in entries)), total_assignments=len(entries),
        original_map_sha256=hashlib.sha256(map_bytes).hexdigest(),
        unchanged_lines_sha256=hashlib.sha256(''.join(unchanged).encode('utf-8')).hexdigest(),
        original_country_records_sha256=original_countries_hash,
        siberia_policy='Freeze North Asia region plus longitude >=60E and latitude >=48N; no Siberian ownership, title or geometry changes.',
        preservation='Only owner/controller/core fields of the listed neutral, habitable land rows change. All pre-existing cores and claims retained. Geometry, connections, demography, terrain, goods, other campaigns and simulation unchanged.',
        limits='Conservative coarse-province jurisdiction approximations, not town-level borders. New banners are labelled gameplay placeholders. More active AI nations add workload; no performance-budget increase or speed claim.',
        deferred=deferred if deferred is not None else ['Other neutral provinces need further territorial evidence.', 'Nedong is blocked by existing Himalayan geometry: explicitly documented nearby capital proxy.', 'Ife and Lake Titicaca seats intersect existing impassable land; no ownership assigned.', 'Arborea historical seat is already Aragon-owned: no existing owner overwritten.', 'Ternate island lacks its own land province: no Halmahera ownership substituted.', 'Andean coast cells are too coarse for confident separation of small coastal states in this pass.'])
    reference_path = ROOT / 'data/countries/capital_reference_1400.json'
    reference = json.loads(reference_path.read_text(encoding='utf-8'))
    for item in new_records:
        record = item['record']
        reference['countries'][record['tag']] = dict(latitude=item['latitude'], longitude=item['longitude'],
            modern_place=record['capital_name'], historical_sources=record['historical_sources'],
            coordinate_source='Approximate historical district/seat; existing province selected explicitly in '+release+'.',
            review_status=record['historical_context'])
    (ROOT / MAP).write_bytes(''.join(output).encode('utf-8'))
    report_path = ROOT / ('data/scenarios/neutral_ownership_1400_'+release+'.json')
    for path, data in [(countries_path, countries), (flags_path, flags), (reference_path, reference), (report_path, report)]:
        path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps(dict(assignments=len(entries), new_tags=[i['record']['tag'] for i in new_records], counts=report['counts'])))


if __name__ == '__main__':
    main()
