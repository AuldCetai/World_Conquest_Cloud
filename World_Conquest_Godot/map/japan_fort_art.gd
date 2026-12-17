extends RefCounted
## Orthographic fort tiles. Columns are four development tiers, rows Japan and Ryukyu.
## Local +Y is the road entrance. The baked atlas includes its mip chain.
const CACHE := "res://map/japan_fort_art.bin"
const TILE := 256
const WIDTH := 4 * TILE
const HEIGHT := 2 * TILE
static var _texture: ImageTexture

static func texture() -> Texture2D:
	if _texture != null: return _texture
	var img: Image
	if FileAccess.file_exists(CACHE):
		var length := 4 # final 1x1 after the 2x1 mip
		var side := HEIGHT
		while side > 0:
			length += 8*side*side
			side >>= 1
		var data := FileAccess.get_file_as_bytes(CACHE).decompress(length,FileAccess.COMPRESSION_DEFLATE)
		if data.size() == length:
			img = Image.create_from_data(WIDTH,HEIGHT,true,Image.FORMAT_RGBA8,data)
	if not img: img = build()
	_texture = ImageTexture.create_from_image(img)
	return _texture

const BANK := [
	"M-100-13L-79-60L-56-60L-37-92L23-99L52-74L81-67L78-40L102-22L90 30L67 45L61 73L27 83L19 99H-26L-47 76L-75 63L-73 29L-98 17Z",
	"M-97-15Q-85-59-56-54C-32-53-44-101 5-100Q56-100 61-69C65-47 97-45 99-12Q104 26 74 47C56 60 79 82 32 92Q-27 111-48 83C-63 63-81 85-91 46Q-106 10-97-15Z"
]
const INNER := [
	"M-70-11L-44-61L21-69L59-53L69 1L41 6L34 31L-24 34L-50 13L-67 13Z",
	"M-63-18C-58-55-27-48-18-68Q16-90 53-55Q75-15 58 3C30 26 48 44 14 42C-16 40-15 25-42 23Q-72 18-63-18Z"
]
const TONES := [
	["#74999b","#476574","#325263","#213b4d","#f0deac"],
	["#e27840","#b4542b","#8e3924","#70281b","#ffdc91"],
	["#d7ad64","#a37645","#7e5537","#633f2c","#f4db9e"]
]
const ART := """<defs>
<radialGradient id="sand" cx=".40" cy=".35" r=".75">
<stop offset="0" stop-color="#f6da9d"/><stop offset=".69" stop-color="#c1a16a"/><stop offset="1" stop-color="#907444"/>
</radialGradient>
<radialGradient id="lawn" cx=".44" cy=".36" r=".69">
<stop offset="0" stop-color="#f1d8a1"/><stop offset=".68" stop-color="#c5b77c"/><stop offset="1" stop-color="#9c914b"/>
</radialGradient>
<g id="tree">
<ellipse cx="1" cy="2" rx="8" ry="7" fill="#192116" opacity=".53"/>
<path d="M-7 0L-5-5L2-7L7-3L6 4L1 7L-5 5Z" fill="#354725" stroke="#2d321e"/>
<path d="M-7 0L-5-5L1-7L5-4L3 2L-2 4Z" fill="#6a7938"/>
<path d="M-6-2L-4-5L1-6L-1-3L-2-1Z" fill="#a5a55a"/>
<path d="M1 1L3-2L5 0L2 2Z" fill="#8d9543"/>
<path d="M-5-1Q-6-4-3-4L1-6Q4-4 2-3L-2-2L-2 2Z" fill="#8a9b49"/>
<path d="M-4-2L-2-4L0-4M-1 0L1-2M3 0L4-2" stroke="#bac264" fill="none"/>
</g>
<g id="bridge">
<path d="M-13 94H13V122H-13Z" fill="#5a3d24" stroke="#382917" stroke-width="2"/>
<path d="M-10 95H10V123H-10Z" fill="#d2a15d"/>
<path d="M-10 100H10M-10 105H10M-10 110H10M-10 115H10M-10 120H10" stroke="#80512f" stroke-width="1.3"/>
<path d="M-12 94V122M12 94V122" stroke="#f7d087" stroke-width="2"/>
<path d="M-13 120H-10M10 120H13M-13 109H-10M10 109H13" stroke="#713920" stroke-width="3"/>
</g>
</defs>"""

static func _roof(tone:int, x:float, y:float, width:float, height:float, angle:float=0.) -> String:
	var p: Array = TONES[tone]
	var s := '<g transform="translate(%s %s) rotate(%s) scale(%.4f %.4f)">'%[x,y,angle,width/60.,height/36.]
	s += '<path d="M-28-12H36V26H-28Z" fill="#382012" opacity=".47"/>'
	s += '<path d="M-28-18H28V19H-28Z" fill="#fff3cd" stroke="#442616" stroke-width="4"/>'
	s += '<path d="M-30-18Q0-14 30-18Q26 0 30 18Q0 14-30 18Q-26 0-30-18Z" fill="%s" stroke="#29231e" stroke-width="3"/>'%p[0]
	s += '<path d="M-29-17L-15 0L-29 17Q-25 0-29-17Z" fill="%s"/><path d="M29-17L15 0L29 17Q25 0 29-17Z" fill="%s"/>'%[p[1],p[2]]
	s += '<path d="M-29 17L-15 0H15L29 17Q0 13-29 17Z" fill="%s"/>'%p[3]
	s += '<path d="M-18-12V12M-14-14V14M-10-14V14M-6-14V14M-2-14V14M2-14V14M6-14V14M10-14V14M14-14V14M18-12V12" stroke="#e6ecdc" stroke-opacity=".27"/>'
	s += '<path d="M-29-17L-15 0L-29 17M29-17L15 0L29 17M-15 0H15" fill="none" stroke="%s" stroke-width="1.6"/>'%p[4]
	return s+'<path d="M-18-2L-14 2M18-2L14 2" stroke="#ffd277" stroke-width="3"/></g>'

static func _wall(d:String, island:bool, inner:bool, wood:bool) -> String:
	var base := "#a37e4b" if wood else "#d2b579" if island else "#918a76"
	var cap := "#f2c16f" if wood else "#fff0bc" if island else "#fff3c9"
	var edge := "#53351f" if wood else "#5b4835" if island else "#464237"
	var s := '<g stroke-linejoin="round" fill="none">'
	s += '<path d="%s" stroke="#342816" stroke-width="21" opacity=".49" transform="translate(2 4)"/>'%d
	s += '<path d="%s" fill="url(#%s)" stroke="#372f21" stroke-width="17"/>'%[d,"lawn" if island else "sand"]
	s += '<path d="%s" stroke="%s" stroke-width="14"/>'%[d,base]
	s += '<path d="%s" stroke="%s" stroke-width="14" stroke-dasharray="1.5 5" opacity=".76"/>'%[d,edge]
	s += '<path d="%s" stroke="%s" stroke-width="9"/>'%[d,edge]
	s += '<path d="%s" stroke="%s" stroke-width="5.6"/>'%[d,cap]
	s += '<path d="%s" stroke="%s" stroke-width="5.6" stroke-dasharray="1 6" opacity=".62"/>'%[d,edge]
	if not wood and not island and not inner:
		s += '<path d="%s" stroke="#374b4c" stroke-width="2.8"/>'%d
	return s+'</g>'

static func _fort(island:bool, stage:int) -> String:
	var r := int(island)
	var rng := RandomNumberGenerator.new()
	rng.seed = 702+r
	var s := '<path d="%s" fill="#42512f" stroke="#494d27" stroke-width="24" stroke-linejoin="round" opacity=".8"/>'%BANK[r]
	for i in 115:
		var a := i*2.4
		var point := Vector2.from_angle(a)*rng.randf_range(92.,111.)
		if point.y>60 and absf(point.x)<24: continue
		s += '<use href="#tree" transform="translate(%.2f %.2f) scale(%.2f)"/>'%[point.x,point.y,rng.randf_range(.66,1.27)]
	s += _wall(BANK[r],island,false,stage==0)
	if stage>=2:
		s += '<g transform="translate(0 -5) scale(.93)">'+_wall(INNER[r],island,true,false)+'</g>'
	for i in 840:
		var c := Vector2.from_angle(i*2.4)*rng.randf_range(27.,86.)
		s += '<path d="M%.1f %.1fh%.1f" stroke="%s" stroke-width="1.3" opacity=".37"/>'%[c.x,c.y,rng.randf_range(.6,1.9),"#ffe6ae" if i%2 else "#805732"]
	var lanes := "M0 94V65L14 50V26L3 13V-11M-66 16L-41 42L14 50L60 27" if island else "M0 98V70L-16 55V35H6V-12M-63-4L-48 35H29L64 11"
	s += '<path d="%s" fill="none" stroke="#96703f" stroke-width="10"/><path d="%s" fill="none" stroke="#f4d396" stroke-width="6"/>'%[lanes,lanes]
	for pt in [[-60,57],[-50,70],[54,61],[55,44],[31,76],[-76,-21],[-52,-37],[37,-57],[66,-22],[-32,-67],[74,28]]:
		s += '<use href="#tree" transform="translate(%d %d) scale(%.2f)"/>'%[pt[0],pt[1],rng.randf_range(.72,1.18)]
	if island:
		if stage>=1:
			s += '<path d="M-18-9H21V18H-18Z" fill="#e1bd7d" stroke="#885332" stroke-width="1.8"/><path d="M-16-3H19M-16 4H19M-16 11H19M-9-8V17M11-8V17M1-8V17" stroke="#ae7742"/><path d="M3-6V14L14 26" stroke="#f8dfa7" stroke-width="4" fill="none"/>'
		s += _roof(2 if stage<2 else 1,-67,12,56,24,76)
		s += _roof(1,68,-7,47,23,-72)
		if stage>=1: s += _roof(1,42,55,32,18,-34)
		if stage>=2: s += _roof(1,14,32,31,16,8)+_roof(2,-34,54,38,18,14)
		if stage>=3: s += _roof(1,-34,4,27,15,76)+_roof(1,33,1,29,15,-75)
		s += _roof(1,0,-35 if stage>=2 else -26,63+stage*2,36+stage,-8)
		if stage>=1: s += _roof(1,0,-35 if stage>=2 else -26,35+stage*3,21+stage,-8)
		if stage>=3: s += _roof(1,-73,53,24,17,24)
	else:
		s += _roof(2 if stage==0 else 0,-67,7,48,22,82)
		s += _roof(0,55,15,51,21,-40)
		if stage>=1: s += _roof(0,-38,55,38,20,19)+_roof(0,54,-58,30,27,11)
		if stage>=2: s += _roof(0,-16,26,38,19)+_roof(0,40,52,31,18,-31)
		if stage>=3: s += _roof(0,85,-11,32,28,11)+_roof(0,-72,-48,32,27,-11)
		s += _roof(0,-4,-24,65+stage*5,47+stage*3,-8)
		if stage>=1: s += _roof(0,-4,-24,42+stage*4,30+stage*3,-8)
		if stage>=3: s += _roof(0,-4,-24,30,21,-8)
	s += '<g transform="translate(%s)"><circle r="7" fill="#5b492d" opacity=".7" cx="1" cy="2"/><circle r="5.6" fill="#435969" stroke="#58402a" stroke-width="3"/><circle r="5.9" fill="none" stroke="#e8c790" stroke-width="2.2" stroke-dasharray="4 1"/></g>' % ("-18 72" if island else "15 62")
	s += '<use href="#bridge"/>'
	s += _roof(r,0,94,42+stage*3,20+stage)
	return s

static func build() -> Image:
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="512" viewBox="0 0 1024 512">'+ART
	for row in 2:
		for stage in 4:
			svg += '<g transform="translate(%d %d)">'%[128+256*stage,128+256*row]+_fort(bool(row),stage)+'</g>'
	var img := Image.new()
	if img.load_svg_from_string(svg+'</svg>',2.) != OK:
		push_error("Cannot rasterise the fort atlas")
		return null
	img.resize(WIDTH,HEIGHT,Image.INTERPOLATE_LANCZOS)
	img.fix_alpha_edges()
	img.generate_mipmaps()
	return img
