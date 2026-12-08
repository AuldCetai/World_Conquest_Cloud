"""Shared immutable geometry loading for opt-in paired GPU probes."""
import base64
import zlib
from renderer_next.contracts import Province,MapGeometry


def rows(text):
    return {r[0]:r for line in text.splitlines()if'|'in line and not line.startswith(';')
            for r in[[v.strip()for v in line.split('|')]]}


def geometry(map_id,payload,records):
    land=payload.get('land_raster_cache',{}).get('polygons',{})
    water=payload.get('water_raster_cache',{}).get('polygons',{})
    provinces=tuple(Province(n,r[1],payload['polygons'][n],tuple(map(float,r[2:4])),
                            fill_rings=land.get(n,water.get(n)))for n,r in sorted(records.items()))
    borders=zlib.decompress(base64.b64decode(payload['render_borders']['data']))
    return MapGeometry(map_id,(payload['width'],payload['height']),'probe',provinces,borders)
