"""Compile curved water ribbons and equal-time, two-way merchant voyages.

All navigation is done here. The renderer reads one immutable texture and
one indexed surface for the entire sea network. No paths enter the save.
"""
import argparse
import hashlib
import json
from pathlib import Path
import struct
import numpy as np
from scipy.ndimage import gaussian_filter1d, minimum_filter1d
from scipy.interpolate import CubicSpline

ROOT = Path(__file__).resolve().parents[1]
COAST = ROOT / 'data/regions/korea'
SRC = COAST / 'seaways.json'
OUT = COAST / 'merchant_fleet.bin'
COLUMNS = 1024


def cumulative(delta):
    return np.r_[0., np.cumsum(delta)]


def ease(x):
    v = np.clip(x, 0., 1.)
    return v*v*(3.-2.*v)


def tangent(pts):
    vec = np.gradient(pts, axis=0)
    return vec/np.maximum(np.linalg.norm(vec, axis=1)[:, None], 1e-8)


def interpolate(u, t, rows):
    return np.column_stack([np.interp(u, t, col) for col in rows.T])


def channel_profile(clear):
    # A headland should narrow the channel well before the ship reaches
    # it. Interpolate a lower envelope, limiting the rate on both banks.
    safe = minimum_filter1d(clear, 9, mode='nearest')
    ramp = .175*np.arange(len(safe))
    incoming = np.minimum.accumulate(safe-ramp)+ramp
    outgoing = np.minimum.accumulate((safe+ramp)[::-1])[::-1]-ramp
    envelope = np.minimum(incoming,outgoing)
    return np.minimum(safe, gaussian_filter1d(envelope, 9, mode='nearest')-.68)


def compile_fleet():
    source = json.loads(SRC.read_bytes())
    campaign = json.loads((ROOT/'data/scenarios/japan_1400/campaign.json').read_bytes())
    assert source['schema'] == 1
    routes, seas = [], ['']
    tracks, verts, uv, rgba, indices = [], [], [], [], []
    ids = set()
    vertex = 0
    for idx, route in enumerate(source['routes']):
        assert route['id'] not in ids and 0 <= route['style'] < 4
        ids.add(route['id'])
        p = np.array(route['points'], dtype=float)
        d = cumulative(np.linalg.norm(np.diff(p[:, :2], axis=0), axis=1))
        assert np.isfinite(p).all() and (np.diff(d)>0).all() and d[-1]>10
        dist = np.linspace(0, d[-1], int(np.ceil(d[-1]))+1)
        path = CubicSpline(d,p[:, :2],bc_type='natural')(dist)
        along = tangent(path)
        # Starboard offsets keep reciprocal traffic separate. Pull lanes
        # together near a narrow cape without touching the surveyed margin.
        right = np.column_stack([-along[:, 1], along[:, 0]])
        clear = np.interp(dist, d, np.minimum(p[:, 2], 22.))
        apron = channel_profile(clear)
        width = np.clip(apron*.84, 1., 18.)
        offset = np.maximum(3.47,np.minimum(.34*width,apron-5.45))
        offset = np.minimum(gaussian_filter1d(offset,6,mode='nearest'),clear-5.55)
        assert offset.min()>3.44
        # Shorten the sail yards in pilot waters as inbound and outbound
        # convoys draw close. Keep the integer part of w for the sight cell.
        reef = 1.-ease((offset-3.5)/1.9)
        length = dist[-1]
        fade_in = max(10., route.get('fog_start', 0))
        fade_out = max(10., route.get('fog_end', 0))
        fade = ease(dist/fade_in)*ease((length-dist)/fade_out)
        meta = {k:route[k] for k in ('id', 'from', 'to', 'style')}
        for port in [meta['from'], meta['to']]:
            if port not in ('china','west'):
                assert port in campaign['provinces'], port
        zones = route.get('sea_zones') or [[0,'']]
        marks = [pair[0] for pair in zones]
        zone_ids = []
        for _, name in zones:
            name = name or ''
            if name:
                assert campaign['provinces'][name]['water'], name
            if name not in seas:
                seas.append(name)
            zone_ids.append(seas.index(name))
        def cell(at):
            return np.array(zone_ids)[np.clip(np.searchsorted(marks,at,side='right')-1,0,len(zone_ids)-1)]
        # Ribbon is sampled in world space. Keep the texture coordinates
        # continuous through bends and include the exact endpoints.
        keep = np.unique(np.r_[np.arange(0,len(path),2), len(path)-1])
        edge = right[keep]*width[keep,None]
        strip = np.stack((path[keep]-edge,path[keep]+edge), axis=1).reshape(-1,2)
        verts.append(strip)
        uv.append(np.column_stack([np.repeat(dist[keep],2), np.tile([-1.,1.],len(keep))]))
        taper = ease(dist/max(27.,fade_in))*ease((length-dist)/max(27.,fade_out))
        colors = np.column_stack([taper[keep], cell(dist[keep])/255., np.full(len(keep),idx/255.), np.ones(len(keep))])
        rgba.append(np.repeat(colors,2,axis=0))
        indices.append(vertex + np.arange(0,len(strip)-2,2)[:,None] + np.array([0,1,2,1,3,2]))
        vertex += len(strip)
        meta['length'] = round(length, 2)
        meta['laps'] = []
        for sign in (1, -1):
            # Prevailing wind blows east-northeast, with a slow spatial
            # veer along the archipelago. Upwind passages take longer.
            line = (path+right*offset[:, None]*sign)[::sign]
            heading = tangent(line)
            wind = -.36+.30*np.sin(line[:,1]*.004+line[:,0]*.002)
            trim = heading[:,0]*np.cos(wind)+heading[:,1]*np.sin(wind)
            speed = (3.4+.85*trim+.34*(1.-trim**2))*(.63+.37*fade[::sign])
            dt = np.linalg.norm(np.diff(line,axis=0),axis=1) / ((speed[1:]+speed[:-1])*.5)
            t = cumulative(dt)
            laps = max(1, round(3600./t[-1]))
            at = np.linspace(0,t[-1],COLUMNS)
            samples = interpolate(at,t,line)
            progress = np.interp(at,t,dist[::sign])
            alpha = np.interp(progress,dist,fade)
            assert np.isfinite(samples).all() and np.min(np.linalg.norm(np.diff(samples,axis=0),axis=1)) > .0001
            pilot = cell(progress)+.4*np.interp(progress,dist,reef)
            tracks.append(np.column_stack([samples,alpha,pilot]))
            meta['laps'].append(laps)
        routes.append(meta)
    assert 0 < len(routes)<256 and len(seas)<256
    arrays = [np.concatenate(a).astype('<f4').tobytes() for a in (verts,uv,rgba)]
    arrays += [np.concatenate(indices).astype('<i4').tobytes(), np.asarray(tracks,dtype='<f4').tobytes()]
    header = dict(routes=routes,seas=seas,columns=COLUMNS,vertices=vertex,indices=len(arrays[3])//4,
                  regions={r['id']:r['sha256'] for r in campaign['region_modules']},
                  sha256=hashlib.sha256(b''.join(arrays)).hexdigest())
    meta = json.dumps(header,separators=(',',':'),ensure_ascii=True).encode()
    return b'WCFLEET1'+struct.pack('<I', len(meta))+meta+b''.join(arrays), header


def check_passages(raw, info):
    from merchant_seaways import Pilot
    import shapely as geo
    # Check the final float32 GPU samples, including the lateral offsets.
    # Separate ships pass port to port. Narrow channels have shortened yards.
    rows = len(info['routes'])*2
    samples = np.frombuffer(raw[-rows*COLUMNS*16:],dtype='<f4').reshape(rows,COLUMNS,4).copy()
    chart = Pilot()
    legs = geo.linestrings(samples[:,:,:2])
    assert all(line.is_simple and not line.intersects(chart.land) for line in legs)
    obstacles = min(chart.widths(row[:,:2]).min() for row in samples)
    passing = min(legs[i].distance(legs[i+1]) for i in range(0,rows,2))
    separate = min(a.distance(b) for i,a in enumerate(legs) for j,b in enumerate(legs) if i//2<j//2)
    print(f"Tracks: {obstacles:.2f} to hazards, {passing:.2f} between directions, {separate:.2f} between voyages")
    assert obstacles>5.3 and passing>6.8 and separate>11.


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('--check',action='store_true')
    raw, info = compile_fleet()
    if args.parse_args().check:
        if OUT.read_bytes()!=raw:
            raise ValueError('Rebuild merchant_fleet.bin')
        check_passages(raw,info)
    else:
        OUT.write_bytes(raw)
    print(f"{len(info['routes'])} lanes, {len(info['seas'])-1} waters, {info['vertices']} strip vertices, {len(raw)} bytes")
