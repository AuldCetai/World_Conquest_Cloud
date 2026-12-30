"""Compile Australian relief for island_relief.gd. See data/regions/southern/AUSTRALIA.md."""
import argparse
from pathlib import Path
import struct
import zlib

import numpy as np
from PIL import Image

from australia_drainage import rasterize
from fetch_australia_elevation import tiles

OUTPUT = Path(__file__).resolve().parents[1] / 'data/regions/southern/australia.bin'
W, H = 2048, 1664
HEADER = struct.Struct('<4sII')


def elevations(folder, lon, lat):
    # Mapzen Terrarium heights in metres, interpolated from Web Mercator
    # pixel centres to the existing equirectangular campaign coordinates.
    parts = list(tiles())
    left, top = min(parts)
    right, bottom = max(parts)
    dem = np.empty(((bottom-top+1)*256, (right-left+1)*256), np.float32)
    for x,y in parts:
        with Image.open(folder/f'{x}-{y}.png') as tile:
            data = np.asarray(tile, np.float32)
        i,j = (y-top)*256, (x-left)*256
        dem[i:i+256,j:j+256] = data[:,:,0]*256 + data[:,:,1] + data[:,:,2]/256 - 32768
    x = ((lon+180)*(128/360)-left)*256-.5
    y = (64*(1-np.arcsinh(np.tan(np.deg2rad(lat)))/np.pi)-top)*256-.5
    iy,ix = y.astype(int)[:,None], x.astype(int)[None,:]
    fy,fx = (y[:,None]-iy).astype('f'), (x[None,:]-ix).astype('f')
    a = dem[iy,ix]*(1-fx) + dem[iy,ix+1]*fx
    b = dem[iy+1,ix]*(1-fx) + dem[iy+1,ix+1]*fx
    return np.maximum(a*(1-fy) + b*fy, 0)


def smooth(z, r=1):
    for axis in (0,1):
        z = (.25*np.roll(z,r,axis) + .5*z + .25*np.roll(z,-r,axis))
    return z


def hills(z):
    # NW illumination. Multiple baselines keep modest scarps distinct from
    # the nearly level interior without painting every high plateau as rock.
    light = np.zeros_like(z)
    rough = np.zeros_like(z)
    s = z
    for stride, strength, metres in [(1,.54,62.),(2,.30,106.),(5,.16,158.)]:
        dx = (np.roll(s,-stride,1)-np.roll(s,stride,1)) / metres
        dy = (np.roll(s,-stride,0)-np.roll(s,stride,0)) / metres
        soft = smooth(s,stride)
        light += strength*(.78*np.tanh(.51*dx+.64*dy)+.48*np.tanh((s-soft)*1.8/metres))
        rough += strength*np.tanh(np.hypot(dx,dy)*.51)
        s = soft
    return .5+.48*light, .56*rough+.44*smooth(rough,2)


def rgba(*planes):
    return np.stack([np.clip(a*255+.5,0,255).astype('uint8') for a in planes],axis=-1).tobytes()


def bake(folder, refs):
    from australia_biomes import sample
    # Downsample the 2x survey after computing slopes, so even thin ridges
    # are represented. The atmosphere and sand directions vary more slowly.
    def half(z):
        return (z[::2,::2]+z[1::2,::2]+z[::2,1::2]+z[1::2,1::2])*.25
    def grid(w,h):
        return 111.5+(np.arange(w)+.5)*43/w, -9.5-(np.arange(h)+.5)*35/h
    lon,lat = grid(W*2,H*2)
    terrain = elevations(folder,lon,lat)
    # Start on the native sample grid. A second, broader relief pass
    # keeps contrast at the continental scale after mip filtering.
    light,rock = hills(terrain)
    z = half(terrain)
    light,rock = half(light),half(rock)
    del terrain
    wide,slopes = hills(smooth(z))
    light = .81*light+.19*wide
    rock = .8*rock+.2*slopes
    wet,salt = rasterize(refs,W,H)
    climate = np.empty((4,H,W), np.float32)
    lon,lat = grid(W,H)
    for i in range(0,H,128):
        chunk = np.meshgrid(lon.astype('f'),lat[i:i+128].astype('f'))
        climate[:,i:i+128] = sample(*chunk)
    dry,sand,bearing,pans = climate
    salt = np.maximum(salt,pans)
    if not np.isfinite(climate).all():
        raise ValueError('Non-finite Australian terrain')
    data = rgba(z/2150.,light,rock,salt) + rgba(half(dry),half(sand),half(bearing),half(wet))
    OUTPUT.write_bytes(HEADER.pack(b'AUR1',W,H)+zlib.compress(data,6))
    print('Australian relief', W,H,'file',OUTPUT.stat().st_size,'base bytes',len(data))
    for x,y in [(148.3,-36.45),(125,-24),(137,-25),(145.45,-16.7),(130,-31),(137.3,-28.45),(146.4,-42)]:
        i,j = abs(lat-y).argmin(),abs(lon-x).argmin()
        print(x,y,'metres',int(z[i,j]),'shade, rough, salt, dry, sand, dir, wet',
              [round(float(a[i,j]),2) for a in (light,rock,salt,dry,sand,bearing,wet)])


if __name__ == '__main__':
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument('tiles', type=Path)
    args.add_argument('natural_earth', type=Path)
    opt = args.parse_args()
    bake(opt.tiles,opt.natural_earth)
