"""Offline visual finishing stage for regional rebuilds; never edits a save.

Rebinds static service sites and roads to current cells, deduplicates ports,
and bakes bounded Chinese cart routes from the actual rendered road ribbons.
Output is a hash-guarded presentation sidecar, not campaign/simulation data.
Run after final geometry/reference publication and before selector previews.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np
import shapely as g

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = Path('data/regions/visual_scenery.json')
TRAFFIC = Path('data/regions/ming/carts.bin')
MAX_ROUTES = 384


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def geometry(module):
    # Rings are already the renderer's solid fill parts; use the same footprint.
    return {pid: g.union_all([g.Polygon(r) for r in rings if len(r) >= 3])
            for pid, rings in module.get('polygons', {}).items()}


def site_bindings(module, provinces):
    """Keep physical sites fixed; choose the containing current province.

    A site outside this pack's land is omitted rather than dragged across sea.
    Merged cells keep one functional port/fort; multiple decorative hamlets may
    still occupy their original lots. No simulation building is added/removed.
    """
    cells = geometry(module)
    ids = sorted(pid for pid in cells if pid in provinces and not provinces[pid].get('water'))
    if not ids:
        return {}
    tree = g.STRtree([cells[pid] for pid in ids])

    def owner(point):
        hits = tree.query(g.Point(point[:2]), predicate='covered_by')
        return min((ids[int(i)] for i in hits), default=None)

    result = {'towns': {}, 'fort_sites': {}, 'harbors': [], 'road_paths': {}}
    for field in ('towns', 'fort_sites'):
        for old, row in sorted(module.get(field, {}).items()):
            point = row.get('site', row.get('point', []))
            if len(point) < 2:
                continue
            anchor = [(point[0]+point[2])*.5, (point[1]+point[3])*.5] if len(point) == 5 else point
            pid = owner(anchor)
            if pid is None and old in cells and old in provinces:
                pid = old  # Existing surveyed lots can straddle the shore.
            if pid is not None and not provinces[pid].get('impassable', False):
                # Prefer the largest existing settlement after a merge.
                current = result[field].get(pid)
                size = point[-1] if len(point) in (3, 5) else row.get('radius', 0)
                old_point = current.get('site', []) if current else []
                previous = old_point[-1] if len(old_point) in (3, 5) else (current.get('radius', 0) if current else -1)
                if size > previous:
                    result[field][pid] = copy.deepcopy(row)
    ports = {}
    for row in module.get('harbors', []):
        # Harbor point lies in the water; its landward connector identifies owner.
        connector = row.get('connector', [])
        candidates = [*connector, row.get('point', [])]
        pid = next((p for point in candidates if len(point) >= 2 and (p := owner(point))), None)
        if pid is None or provinces[pid].get('impassable', False) or not provinces[pid].get('sea_id'):
            continue
        if pid not in ports or row.get('scale', 0) > ports[pid].get('scale', 0):
            ports[pid] = dict(copy.deepcopy(row), province=pid)
    result['harbors'] = [ports[pid] for pid in sorted(ports)]
    # Clip existing road surfaces into the new cells, retaining bends and gaps.
    for paths in module.get('road_paths', {}).values():
        for path in paths:
            if len(path) < 2:
                continue
            points = np.asarray(path, dtype=float)
            line = g.LineString(points[:, :2])
            distances = np.r_[0., np.linalg.norm(np.diff(points[:, :2], axis=0), axis=1).cumsum()]
            for index in tree.query(line, predicate='intersects'):
                pid = ids[int(index)]
                if provinces[pid].get('impassable', False):
                    continue
                pieces = g.intersection(line, cells[pid])
                for piece in g.get_parts(pieces):
                    if piece.geom_type == 'LineString' and piece.length > .001:
                        xy = g.get_coordinates(piece)
                        stations = g.line_locate_point(line, g.points(xy))
                        # Preserve the renderer's [x,y,normal_x,normal_y,arc] layout.
                        if points.shape[1] > 2:
                            extra = np.column_stack([np.interp(stations, distances, points[:, col])
                                                     for col in range(2, points.shape[1])])
                            xy = np.column_stack([xy, extra])
                        result['road_paths'].setdefault(pid, []).append(xy.round(6).tolist())
    return result


def sample_traffic(segments, cells, limit=MAX_ROUTES):
    """Equal-distance samples with complete crossed-province sight membership."""
    ids = sorted(cells)
    tree = g.STRtree([cells[pid] for pid in ids])
    # Decode/merge rendered road center segments, never use straight march links.
    lines = g.line_merge(g.union_all(g.linestrings(segments)))
    candidates = []
    for line in g.get_parts(lines):
        if line.geom_type != 'LineString' or line.length < 18:
            continue
        for start in np.arange(0, line.length - 17.9, 64.):
            end = min(start + 64., line.length)
            samples = g.get_coordinates(g.line_interpolate_point(line, np.linspace(start+.05, end-.05, 96)))
            curve = g.LineString(samples)
            hits = tree.query(curve, predicate='intersects')
            members = sorted(ids[int(i)] for i in hits)
            if not members:
                continue
            # Reject shoreline crossings not accounted for by any land cell.
            footprint = g.union_all([cells[pid] for pid in members]).buffer(.02)
            if not footprint.covers(curve):
                continue
            ticket = hashlib.sha256(samples.astype('<f4').tobytes()).digest()
            candidates.append((ticket, samples, members))
    chosen = sorted(candidates, key=lambda row: row[0])[:limit]
    return (np.asarray([row[1] for row in chosen], dtype='<f4').reshape(-1, 96, 2),
            [row[2] for row in chosen], len(candidates))


def build(root=ROOT, apply=False, snapshot=None, rebind_sites=False):
    root = Path(root)
    campaign = read(root/'data/scenarios/japan_1400/campaign_frontier.json')
    packs = {}
    for pack in campaign['region_modules']:
        path = root/pack['geometry'].removeprefix('res://')
        if digest(path) != pack['sha256']:
            raise ValueError(f"Stale geometry: {pack['id']}")
        module = read(path)
        if module['id'] == 'ryukyu':
            module['towns'] = read(root/'data/regions/ryukyu/scenery.json').get('towns', {})
        if pack['id'] != 'seaways':
            packs[pack['id']] = (path, module)
    generated = {'schema': 1, 'campaign_sha256': digest(root/'data/scenarios/japan_1400/campaign_frontier.json'), 'packs': {}}
    report = {}
    for key, (path, module) in packs.items():
        bindings = site_bindings(module, campaign['provinces'])
        generated['packs'][key] = {'geometry_sha256': digest(path)}
        if rebind_sites:
            generated['packs'][key].update(bindings)
        report[key] = {field: len(rows) for field, rows in bindings.items()}
    if 'frontier' in packs and 'ryukyu' in packs:
        from prepare_island_links import bake, NEW_FERRIES, key
        p = campaign['provinces']
        if all(key(b) in p[key(a)].get('ferry_neighbors', {}) for a, b in NEW_FERRIES):
            geometry_packs = {k: dict(item[1], **generated['packs'][k]) for k, item in packs.items()}
            additions, _ = bake(root, campaign, geometry_packs)
            generated['packs']['frontier'].update(additions)
            report['island_marches'] = len(additions['island_marches'])
    # Road strips are world-space and remain valid across ownership changes.
    from road_mesh_axes import rendered_axes
    samples, members, candidates = sample_traffic(rendered_axes(root/'data/regions/ming/roads.bin'), geometry(packs['ming'][1]))
    raw = samples.tobytes()
    generated['packs']['ming']['land_traffic'] = {
        'path': 'res://'+TRAFFIC.as_posix(), 'sha256': hashlib.sha256(raw).hexdigest(),
        'provinces': members, 'roads_sha256': digest(root/'data/regions/ming/roads.bin')}
    report['traffic'] = {'routes': len(members), 'candidates': candidates, 'bytes': len(raw), 'limit': MAX_ROUTES}
    if apply:
        if snapshot is None:
            raise ValueError('An explicit snapshot directory is required before publishing scenery.')
        snapshot = Path(snapshot).resolve()
        if snapshot == root.resolve() or root.resolve() in snapshot.parents:
            raise ValueError('Keep the snapshot outside the application directory.')
        for relative in (OUTPUT, TRAFFIC, Path("data/regions/frontier/overland.bin"), Path("data/regions/scenery_cache_manifest.json")):
            source = root/relative
            target = snapshot/relative
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.exists():
                raise ValueError(f'Snapshot already exists: {target}')
            if source.exists():
                shutil.copy2(source, target)
        (root/TRAFFIC).write_bytes(raw)
        (root/OUTPUT).write_text(json.dumps(generated, separators=(',', ':'))+'\n', encoding='utf-8')
        import frontier_land_trade
        previous = frontier_land_trade.ROOT, frontier_land_trade.SOURCE, frontier_land_trade.OUTPUT
        frontier_land_trade.ROOT = root
        frontier_land_trade.SOURCE = root/'data/scenarios/japan_1400/campaign_frontier.json'
        frontier_land_trade.OUTPUT = root/'data/regions/frontier/overland.bin'
        try:
            frontier_land_trade.main()
        finally:
            frontier_land_trade.ROOT, frontier_land_trade.SOURCE, frontier_land_trade.OUTPUT = previous
        report['overland_chart'] = {'bytes': (root/'data/regions/frontier/overland.bin').stat().st_size}
        from scenery_cache_manifest import refresh
        refresh(root, ('regional_scenery', 'overland_markets'))

    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply', action='store_true')
    parser.add_argument('--snapshot', type=Path)
    parser.add_argument('--rebind-sites', action='store_true', help='Publish repaired service/road bindings after a geometry rebuild')
    args = parser.parse_args()
    print(json.dumps(build(apply=args.apply, snapshot=args.snapshot, rebind_sites=args.rebind_sites), indent=2))
