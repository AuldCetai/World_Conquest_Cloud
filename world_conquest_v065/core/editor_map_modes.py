"""Editor presentation from the working configuration, without game state."""
import json
from functools import lru_cache
from core.religion_colors import religion_color
MODES=('Political','Religious','Connections','Trade','Terrain','Vegetation','Markets','Areas','Provinces')
TERRAIN_COLORS={'Plains':'#b7b977','Hills':'#a28c64','Highlands':'#8d7968','Mountains':'#b4b7bb','Desert':'#dfc282','Ocean':'#17394c','Marshland':'#5d9691','Savanna':'#c2b36a'}
VEGETATION_COLORS={'Grassland':'#a7b971','Sparse':'#c5bb91','Shrubland':'#929c61','Forest':'#447858','Jungle':'#245c43','Wetland':'#648e91','Tundra':'#acb7ad','None':'#b7b4a3','Farmlands':'#d9c778'}

def starting_markets(document):
    """Preview starting catchments with the same rebuild rules as the game."""
    from core.regional_markets import MarketSystem
    tags={c['tag']:i for i,c in enumerate(document.countries['countries'])}
    tags.setdefault('Neutral',len(tags))
    rows={p:document.full_row(p) for p in document.rows}
    owners={p:tags[r[4]] for p,r in rows.items()}
    controllers={p:tags.get(json.loads(r[10]).get('tag',r[4]),owners[p]) for p,r in rows.items()}
    economy={p:json.loads(r[12]) for p,r in rows.items()}
    capitals={tags[c['tag']]:c.get('capital_provinces',{}).get(document.map_id,c.get('capital_province')) for c in document.countries['countries']}
    system=MarketSystem()
    system.assignment_overrides=document.catalogs.get('historical_markets.json',{}).get('assignments',{}).get(document.map_id,{})
    system.centre_definitions=document.catalogs.get('historical_markets.json',{}).get('maps',{}).get(document.map_id,[])
    system.rebuild({p:(float(r[2]),float(r[3]),r[1]) for p,r in rows.items()},
        {p:list(filter(None,r[5].split(';'))) for p,r in rows.items()},owners,controllers,economy,capitals,{},
        {p for p,props in economy.items() if props.get('impassable')},
        transit_only={p for p,props in economy.items() if props.get('uninhabited')})
    return system

@lru_cache(maxsize=2048)
def market_color(key):
    import colorsys,hashlib
    hue=int(hashlib.sha256(key.encode()).hexdigest()[:8],16)/0xffffffff
    return '#%02x%02x%02x'%tuple(round(v*255) for v in colorsys.hsv_to_rgb(hue,.45,.82))

from core.goods_visuals import COLORS as GOOD_COLORS
def province_good(document,name):
    row=document.full_row(name);props=json.loads(row[12])
    if row[1] in ('Sea Zone','Ocean') or props.get('impassable') or props.get('uninhabited'):return None
    good={'trade':'spices','horses':'livestock'}.get(row[6],row[6])
    return good if good in GOOD_COLORS else None
def province_colors(document,mode):
    countries={c['tag']:c.get('color','#8793a2') for c in document.countries['countries']}
    profiles=document.catalogs.get('historical_demographics_1400.json',{}).get('maps',{}).get(document.map_id,{})
    markets=starting_markets(document) if mode=='Markets' else None
    areas={p:a for a in document.catalogs.get('areas.json',{}).get('maps',{}).get(document.map_id,{}).get('areas',{}).values() for p in a['provinces']} if mode=='Areas' else {}
    colors={}
    for name,raw in document.rows.items():
        row=document.full_row(name);props=json.loads(row[12])
        if row[1] in ('Sea Zone','Ocean'):color='#17394c'
        elif props.get('impassable'):color='#55594e'
        elif mode=='Areas':color=areas.get(name,{}).get('color','#6b7280')
        elif mode=='Terrain':color=TERRAIN_COLORS.get(row[7],'#6b7280')
        elif mode=='Vegetation':color=VEGETATION_COLORS.get(row[8],'#6b7280')
        elif mode=='Markets':color=market_color(markets.markets[markets.assignment[name]].get('hub',markets.assignment[name])) if name in markets.assignment else '#6b7280'
        elif mode=='Religious':
            faiths=profiles.get(name,{}).get('religions',{})
            color=religion_color(max(sorted(faiths),key=faiths.get)) if faiths else '#6b7280'
        elif mode=='Trade':color=GOOD_COLORS.get(province_good(document,name),'#55594e')
        elif mode=='Connections':color='#718578'
        else:color=countries.get(row[4],'#8b9c70')
        colors[name]=color
    return colors
def connection_pairs(document):
    return sorted({tuple(sorted((p,q))) for p,row in document.rows.items() for q in filter(None,row[5].split(';')) if q in document.rows and q!=p})

def good_icon(canvas,good,x,y,*,tags=()):
    """Small code-native pictograms. Return local coordinates for fixed-size zoom."""
    if good not in ('food','wood','iron','spices','wool','salt'):
        from core.goods_visuals import photo
        item=canvas.create_image(x,y,image=photo(canvas,good,18),tags=tags)
        return [(item,(0,0))]
    items=[]
    def add(method,coords,**options):
        item=getattr(canvas,'create_'+method)(*[v+(x if i%2==0 else y) for i,v in enumerate(coords)],tags=tags,**options)
        items.append((item,tuple(coords)))
    add('oval',(-9,-9,9,9),fill='#15222b',outline='#c4d0d5',width=1)
    if good=='food':
        add('line',(0,6,0,-6),fill='#e9bd4a',width=1.5)
        for z in (-4,0,4):
            add('polygon',(0,z,-5,z-3,-4,z+1),fill='#e9bd4a',outline='')
            add('polygon',(0,z,5,z-3,4,z+1),fill='#e9bd4a',outline='')
    elif good=='wood':
        add('rectangle',(-1,1,2,7),fill='#c99662',outline='')
        add('polygon',(0,-7,-6,3,6,3),fill='#70bf7b',outline='')
    elif good=='iron':
        add('polygon',(-6,-4,6,-4,4,0,0,1,1,4,5,4,5,6,-5,6,-5,4,-1,4,-2,0,-6,-1),fill='#adbccd',outline='')
    elif good=='spices':
        add('polygon',(-4,-4,4,-3,5,0,2,4,-5,6,-1,2,0,-1,-4,-2),fill='#ef6652',outline='')
        add('line',(-3,-4,-1,-7,2,-7),fill='#7bbf67',width=2)
    elif good=='wool':
        for box in ((-6,-2,1,5),(-3,-6,4,3),(0,-2,7,5)):add('oval',box,fill='#ebe0f6',outline='')
    elif good=='salt':add('polygon',(0,-7,6,-2,4,5,-4,5,-6,-2),fill='#e9f8ff',outline='#9bc8da',width=1)
    return items
