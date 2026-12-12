"""Overhead construction artwork, using the settlement atlas's roof materials."""
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter
from generate_japanese_settlements import Materials, SS, draw_roof, points_scaled, transform

ROOT = Path(__file__).resolve().parents[1]
CELL = 96
# Group of roofs and outdoor work areas, in plan. Each type has its own footprint.
PLANS = {
    "Farm": ([(29,32,28,12,-9),(57,26,16,10,5)], [("paddy",48,60),("sheaves",18,46)]),
    "Mine": ([(65,36,23,11,8),(72,57,15,9,-7)], [("quarry",34,51),("ore",60,69)]),
    "Market": ([(25,55,18,10,82),(65,42,21,10,74)], [("stalls",44,42),("stalls",44,63)]),
    "Fort": ([(45,44,31,20,0),(44,44,20,11,0)], [("rampart",46,48)]),
    "Smithy": ([(37,40,33,16,-7),(26,60,15,10,9)], [("forge",60,52),("coal",61,69)]),
    "Weavery": ([(33,49,39,14,78),(59,31,18,10,-4)], [("linen",60,61)]),
    "Paper Mill": ([(38,36,32,14,-4),(59,52,16,11,87)], [("paper",33,62),("wheel",69,36)]),
    "Porcelain Kiln": ([(29,37,23,13,-8),(35,63,29,12,8)], [("kilns",64,46)]),
    "Luxury Weavery": ([(46,33,40,15,0),(27,51,22,10,83)], [("silk",55,61),("vats",74,47)]),
    "Glassworks": ([(32,40,29,15,-9),(41,62,24,12,10)], [("glass",65,51)]),
    "Jeweler": ([(35,49,28,15,85),(54,33,25,11,8)], [("benches",59,59)]),
    "Armory": ([(33,48,44,14,83),(60,35,28,13,-4)], [("racks",61,62)]),
    "Wineyard": ([(36,32,25,13,5),(63,37,16,10,13)], [("vines",48,64),("vats",71,49)]),
    "Courthouse": ([(47,34,41,17,0),(26,51,21,10,88),(69,51,19,10,88),(46,70,19,8,0)], [("court",47,53)]),
}


def paint_workyard(pen, kind, x, y, rng):
    def poly(points, fill, outline=None):
        pen.polygon(points_scaled([(x+a, y+b) for a,b in points]), fill, outline)
    def line(points, fill, width=1):
        pen.line(points_scaled([(x+a, y+b) for a,b in points]), fill, max(1, round(width*SS)))
    def disc(a,b,r,fill,edge):
        pen.ellipse(points_scaled([(x+a-r,y+b-r),(x+a+r,y+b+r)]), fill, edge, SS)
    if kind in ("paddy","vines"):
        for i in range(2):
            dx = (i-.5)*18
            poly([(dx-8,-10),(dx+8,-12),(dx+10,9),(dx-6,12)], "#80915f" if kind=="paddy" else "#716346", "#5a6547")
            for j in range(4):
                a = dx-5+j*3
                line([(a,-8),(a+2,9)], "#b9b66e" if kind=="paddy" else "#394d31", 1.4)
    elif kind == "quarry":
        for scale, color in [(1,"#a38f73"),(.77,"#796f64"),(.52,"#56534d"),(.24,"#2f3230")]:
            poly([(a*scale,b*scale) for a,b in [(-18,-5),(-8,-16),(11,-13),(17,-3),(12,12),(-8,15),(-17,5)]], color)
        line([(-15,12),(-6,7),(4,9),(12,4)], "#c1ac85", 1.8)
    elif kind == "rampart":
        poly([(-28,-20),(24,-23),(28,19),(-24,23)], "#93836a", "#514b3d")
        poly([(-22,-15),(19,-17),(21,14),(-19,17)], "#b7a481")
        for a,b in [(-25,-20),(24,-21),(-23,21),(25,18)]:
            poly([(a-4,b-4),(a+4,b-4),(a+4,b+4),(a-4,b+4)], "#515a59", "#343b3c")
    elif kind in ("linen","paper","silk","racks","benches","stalls"):
        colors = {"linen":["#a8a38b","#bac0ab"],"paper":["#d4cbb3","#e6dfc7"],
                  "silk":["#a75865","#caba7c","#7778a2"],"racks":["#666a67","#957b52"],
                  "benches":["#85705b","#b29b6b"],"stalls":["#aa6c59","#d1b281","#838b71"]}[kind]
        for n in range(3):
            a,b = ((n-1)*8,rng.uniform(-2,2)) if kind=="stalls" else (0,(n-1)*5)
            w,h = (3.3,5) if kind=="stalls" else (10,1.8)
            poly([(a-w,b-h),(a+w,b-h),(a+w,b+h),(a-w,b+h)], colors[n%len(colors)], "#584a3a")
            line([(a-w,b),(a+w,b)], "#c5b694", .6)
    elif kind in ("kilns","forge","glass","vats","wheel"):
        if kind == "wheel":
            disc(0,0,8,"#7f7051","#443c30")
            for i in range(8):
                angle = math.tau*i/8
                line([(0,0),(7*math.cos(angle),7*math.sin(angle))], "#b9aa89")
        else:
            count = 3 if kind in ("vats","kilns") else 2
            for i in range(count):
                a,b = [(0,-6),(-5,5),(7,7)][i]
                radius = 4 if kind=="vats" else 6
                disc(a,b,radius,"#ab7956","#57483e")
                disc(a,b,radius*.48,{"vats":"#59453b","glass":"#79a09c","kilns":"#91735e","forge":"#66574a"}[kind],"#6b5544")
    elif kind == "court":
        poly([(-11,-9),(11,-9),(11,9),(-11,9)], "#c1b399", "#96866e")
        line([(-9,0),(9,0)], "#a7977f", .8)
    else:
        for i in range(11):
            a,b,r = rng.uniform(-7,7),rng.uniform(-5,5),rng.uniform(1.3,3)
            disc(a,b,r,{"sheaves":"#b9a565","ore":"#8e8d84","coal":"#484643"}[kind],"#675e4c")


def render(material, index, japan, name):
    rng = random.Random(1837 + index)
    image = Image.new("RGBA", (CELL*SS, CELL*SS))
    roofs, props = PLANS[name]
    if japan:
        # Storehouses and dwellings share an irregular working yard with the
        # principal workshop. Keep fields, kilns and other identifying props open.
        annexes = {
            "Armory":[(53,76,23,11,7),(78,69,12,8,79)],
            "Courthouse":[(76,71,13,9,83)], "Farm":[(75,68,17,10,78)],
            "Fort":[(47,77,24,10,4)], "Glassworks":[(69,28,21,11,-8),(69,74,16,10,3)],
            "Jeweler":[(39,73,25,11,3),(76,45,17,9,83)], "Luxury Weavery":[(48,77,27,11,5)],
            "Market":[(66,72,21,12,-11),(29,27,18,10,6)],
            "Mine":[(24,73,23,10,8)], "Paper Mill":[(72,73,21,11,-5),(18,50,12,8,81)],
            "Porcelain Kiln":[(58,74,23,11,4),(73,24,16,9,-7)],
            "Smithy":[(69,31,20,10,4),(33,75,18,10,-7)],
            "Weavery":[(65,75,22,12,5),(75,43,17,9,78)], "Wineyard":[(20,66,16,10,76)],
        }
        roofs = roofs + annexes[name]
    # Worn earth follows working entrances and paths. Leave the undisturbed
    # ground between the structures transparent to the local terrain.
    mask = Image.new("L", image.size)
    soil = ImageDraw.Draw(mask)
    for x,y,w,h,angle in roofs:
        pad = [transform((a*w + rng.uniform(-2,2), b*h + rng.uniform(-2,2)),
                         (x,y), math.radians(angle)) for a,b in [(-.59,-.60),(.56,-.63),(.61,.73),(-.58,.65)]]
        soil.polygon(points_scaled(pad), 130)
    for _,x,y in props:
        roof = min(roofs, key=lambda r: math.hypot(x-r[0],y-r[1]))
        bend = ((roof[0]+x)*.5+rng.uniform(-2,2), (roof[1]+y)*.5+rng.uniform(-2,2))
        soil.line(points_scaled([(roof[0],roof[1]),bend,(x,y)]), 115, width=4*SS, joint="curve")
    ground = material.sample("earth", image.size, index).convert("RGBA")
    ground.putalpha(mask.filter(ImageFilter.GaussianBlur(1.3*SS)))
    image.alpha_composite(ground)
    for kind,x,y in props:
        paint_workyard(ImageDraw.Draw(image), kind, x, y, rng)
    for i, (x,y,w,h,angle) in enumerate(roofs):
        finish = "shingle"
        if japan:
            finish = "thatch" if name in ("Farm","Wineyard","Market") or (i >= len(PLANS[name][0]) and i % 2) else "tile"
        design = {"x":x, "y":y, "w":w, "h":h, "angle":angle, "material":finish, "seed":100+index*11+i}
        draw_roof(image, material, design, special=japan and name in ("Fort","Courthouse"))
    bounds = image.getchannel("A").getbbox()
    crop = image.crop(bounds)
    crop.thumbnail((86*SS,86*SS), Image.Resampling.LANCZOS)
    # Normalize transparent padding; small workshops should remain legible
    # alongside a keep at map scale without changing the map-space plot.
    fill = 91 if japan else 86
    factor = min(fill*SS/crop.width, fill*SS/crop.height)
    crop = crop.resize((round(crop.width*factor),round(crop.height*factor)),Image.Resampling.LANCZOS)
    result = Image.new("RGBA",image.size)
    result.alpha_composite(crop,((result.width-crop.width)//2,(result.height-crop.height)//2))
    return result.resize((CELL,CELL), Image.Resampling.LANCZOS)


if __name__ == "__main__":
    catalog = json.loads((ROOT/"data/content/trade_type_1.json").read_text(encoding="utf-8"))["buildings"]
    assert set(PLANS) == set(catalog)
    material = Materials(ROOT/"tools/art_sources/japanese_settlement_materials.jpg")
    atlas = Image.new("RGBA", (4*CELL,8*CELL))
    for index,name in enumerate(sorted(PLANS)):
        for style in range(2):
            tile = render(material,index,style==1,name)
            atlas.paste(tile, ((index%4)*CELL,(index//4+4*style)*CELL))
    # Detached tile and thatch houses grow into open plots between workshops.
    for index, finish in enumerate(("tile","thatch")):
        house = Image.new("RGBA",(CELL*SS,CELL*SS))
        draw_roof(house,material,{"x":48,"y":48,"w":88,"h":47 if index else 43,
                                  "angle":0,"material":finish,"seed":471+index})
        atlas.paste(house.resize((CELL,CELL),Image.Resampling.LANCZOS),((2+index)*CELL,7*CELL))
    # One softly edged packed-earth lane, reused by the district mesh.
    lane = material.sample("earth",(CELL,CELL),192).convert("RGBA")
    edge = Image.new("L",lane.size)
    ink = ImageDraw.Draw(edge)
    for y in range(CELL):
        strength = min(1.,y/(CELL*.25),(CELL-1-y)/(CELL*.25))
        ink.line([(0,y),(CELL-1,y)],fill=round(145*strength))
    lane.putalpha(edge)
    atlas.paste(lane,(2*CELL,3*CELL))
    atlas.save(ROOT/"assets/graphics_lab/building_objects.png", optimize=True)
