extends RefCounted
## Stylised overhead compounds, not additional buildings or historical claims.
## Keep each core inside its settlement disk. All four tiers inherit its lanes.
# Rows 0..3: court, shrine grove, fortified residence, temple.
const SITES := {
	"JPN-000632":0, "JPN-000581":0, "JPN-000198":0, "JPN-000491":0,
	"JPN-000395":1, "JPN-000556":1, "JPN-000415":1, "JPN-000591":1,
	"JPN-000313":2, "JPN-000329":2, "JPN-000388":2, "JPN-000376":2,
	"JPN-000397":2, "JPN-000442":2, "JPN-000546":2, "JPN-000453":2,
	"JPN-000633":3, "JPN-000519":3, "JPN-000577":3, "JPN-000565":3
}
# Maximum outer width in map units, surveyed across all four tiers.
# Separate from the settlement disk: nearby paddies, workshops and lanes
# can limit a site on perfectly dry ground.
const WIDTH := {
	"JPN-000632":10.375, "JPN-000581":9.375, "JPN-000198":9.25, "JPN-000491":7.75,
	"JPN-000395":6.875, "JPN-000556":11., "JPN-000415":10.125, "JPN-000591":9.75,
	"JPN-000313":13., "JPN-000329":10., "JPN-000388":16.5, "JPN-000376":8.75,
	"JPN-000397":11.875, "JPN-000442":7.75, "JPN-000546":13.125, "JPN-000453":10.,
	"JPN-000633":8.875, "JPN-000519":6., "JPN-000577":7.875, "JPN-000565":8.375
}
static var _tiles: ImageTexture
const CACHE := "res://map/japan_landmarks.bin"
const SIDE := 1024

# Tile planes face the four cardinal directions. Thin highlighted eaves,
# ceramic seams, crossed ridge ornaments and cast shadows remain in plan.
const ART := """<defs>
<g id="hall">
<path fill="#292722" opacity=".56" d="M-23-9H26V15H-23Z"/>
<path fill="#d7be92" stroke="#382c25" d="M-23-11H23V12H-23Z"/>
<path fill="#73372b" d="M-21-9H21V10H-21Z"/>
<path fill="#6c8186" stroke="#282527" stroke-width="1.7" d="M-23-11Q0-8 23-11Q21 0 23 11Q0 8-23 11Q-21 0-23-11Z"/>
<path fill="#35414b" d="M-22 10L-12 0H12L22 10Q0 7-22 10"/>
<path fill="#485561" d="M12 0L22-10Q20 0 22 10Z"/>
<path fill="#53646c" d="M-12 0L-22-10Q-20 0-22 10Z"/>
<path stroke="#b3c5b7" opacity=".42" stroke-width=".85" d="M-11-8V8M-8-8V8M-5-8V8M-2-8V8M1-8V8M4-8V8M7-8V8M10-8V8"/>
<path fill="none" stroke="#d6b778" stroke-width="1.2" d="M-23-11L-12 0L-23 11M23-11L12 0L23 11M-15 0H15"/>
<path stroke="#ffdc7f" stroke-width="2.1" d="M-16-2L-13 2M13-2L16 2"/>
</g>
<g id="roof">
<path fill="#392f23" d="M-8-5H9V6H-8Z"/><path fill="#957254" d="M-8-5H8V5H-8Z"/>
<path fill="#d8ae75" d="M-8-5H8L5 0H-5Z"/><path fill="#76533c" d="M-8 5H8L5 0H-5Z"/>
<path stroke="#473427" d="M-6 0H6"/>
</g>
<g id="pine">
<path fill="#27382b" d="M-6-2L-4-5L2-6L7-2L5 2L6 5L-2 7L-5 4Z"/>
<path fill="#536a37" d="M-6-3L-2-7L5-4L3 1L0 5L-5 2Z"/>
<path fill="#8f9b51" d="M-6-2L-2-6L3-4L0-2L-4 0Z"/>
</g>
<g id="gate">
<path stroke="#4c241a" stroke-width="4" d="M-13 0H13M-8 2V-3M8 2V-3"/>
<path stroke="#d44f2d" stroke-width="2.4" d="M-13-1H13"/>
<path stroke="#f1ca74" stroke-width="1.5" d="M-10-2H-7M7-2H10"/>
</g>
</defs>"""

static func _piece(key:String,x:float,y:float,a:float=0.,size:float=1.) -> String:
	return '<use href="#%s" transform="translate(%.2f %.2f) rotate(%.2f) scale(%.2f)"/>' % [key,x,y,a,size]

static func _site(row:int) -> String:
	var edges: String = [
		"M-49-33L-20-44H41L49-22V24L25 41H-36L-49 14Z",
		"M-36-41L4-51L34-37L44-7L31 35L-25 43L-42 14Z",
		"M-51-23L-24-45L13-50L43-31L53 5L27 12L33 33L-15 45L-43 27Z",
		"M-41-34L-15-45L33-41L45-26L39 26L12 42H-31L-47 10Z"
	][row]
	var ink := '<path d="%s" fill="#303521" stroke="#433621" opacity=".55" stroke-width="7" transform="translate(2 3)"/>' % edges
	ink += '<path d="%s" fill="#827955" stroke="#473c2f" stroke-width="3"/>' % edges
	ink += '<path d="%s" fill="#bba478" stroke="#e0ca9f" stroke-width="2" transform="scale(.915)"/>' % edges
	ink += '<path d="%s" fill="none" stroke="#817159" stroke-dasharray="1 3" stroke-width="3" transform="scale(.954)"/>' % edges
	ink += '<path fill="none" stroke="#f4d8a1" opacity=".53" stroke-width=".8" d="M-20 17H24M-18 20H18M-13 22H12M-17 32H15M-14 34H10M-17-33H14M-8-35H19"/>'
	ink += '<path fill="none" stroke="#f3d9ae" stroke-width="5" d="M0 43V-25M-28 5H29"/>'
	match row:
		0:
			ink += '<path stroke="#82422c" stroke-width="5" fill="#d1bb89" d="M-32-24H32V25H-32Z"/><path stroke="#89724c" stroke-width="1.5" d="M-27 21H27M-18 14V21M18 14V21"/>'
			ink += _piece("hall",0,-21,0,1.12)+_piece("hall",0,3,0,.81)
			ink += _piece("hall",-32,0,90,.72)+_piece("hall",32,0,90,.72)+_piece("hall",0,26,0,.55)
		1:
			ink += '<path stroke="#874127" fill="none" stroke-width="3" d="M-23-27H23V11H-23Z"/>'
			ink += _piece("roof",0,-16,0,2.55)+_piece("hall",0,5,0,.78)
			ink += '<path stroke="#eacd96" stroke-width="2" d="M-18-22H18M-9-24V-8M-5-24V-8M0-24V-8M5-24V-8M9-24V-8M-18-22L-13-10M13-10L18-22"/>'
			ink += _piece("gate",0,25)+_piece("gate",0,45,0,.8)
			for i in 6:
				ink += _piece("pine",-32+i%2*4,-21+i*9)+_piece("pine",32-i%2*4,-22+i*9)
		2:
			ink += '<path fill="#8f8c7c" stroke="#545041" stroke-width="4" d="M-37-15L-14-36L20-32L34-13L23 2L3 5L-6 22L-31 13Z"/>'
			ink += _piece("hall",-5,-11,-11,1.13)+_piece("hall",-5,-11,-11,.66)
			ink += _piece("hall",-28,10,75,.62)+_piece("hall",10,27,-14,.62)+_piece("hall",35,-14,74,.45)
			ink += _piece("hall",-22,-32,-25,.38)
		3:
			ink += _piece("hall",0,-21)+_piece("hall",-16,3,0,.63)+_piece("hall",0,28,0,.52)
			ink += '<path d="M16-9L31 5L16 19L1 5Z" fill="#3c444b" stroke="#f0c990" stroke-width="1.5"/><path d="M16-4L25 5L16 14L7 5Z" fill="#52636c" stroke="#c5a77e"/><circle cx="16" cy="5" r="3.3" fill="#ffe096"/>'
	for pair in [[-35,-32],[-42,-28],[36,25],[31,32],[-27,34],[-9,-39],[13,-36],[18,-34]]:
		ink += _piece("pine",pair[0],pair[1])
	return ink

static func texture() -> ImageTexture:
	if _tiles != null: return _tiles
	var atlas: Image
	if FileAccess.file_exists(CACHE):
		# Four bytes per pixel including all mip levels down to one pixel.
		var count := 0
		var size := SIDE
		while size > 0:
			count += size*size*4
			size >>= 1
		var raw := FileAccess.get_file_as_bytes(CACHE).decompress(count,FileAccess.COMPRESSION_DEFLATE)
		if raw.size() == count:
			atlas = Image.create_from_data(SIDE,SIDE,true,Image.FORMAT_RGBA8,raw)
	if atlas == null: atlas = build()
	_tiles = ImageTexture.create_from_image(atlas)
	return _tiles

static func build() -> Image:
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="1024" height="1024" viewBox="0 0 1024 1024">'+ART
	for row in 4:
		var plan := _site(row)
		var lanes: String = [
			"M0 40L3 63L9 72M-42 56Q2 69 36 57L52 28",
			"M0 38Q0 66-8 71M-37 60Q6 64 43 50L50 31",
			"M13 34L3 65L21 66M-44 56Q-12 69 26 58L48 34",
			"M0 35L3 66L19 67M-39 60L34 56L49 29"
		][row]
		plan += '<path fill="none" stroke="#8a6b45" stroke-width="3.7" d="%s"/><path fill="none" stroke="#c3a97b" stroke-width="2.1" d="%s"/>' % [lanes,lanes]
		var rng := RandomNumberGenerator.new()
		rng.seed = 5031+row
		var plots := [Vector2(-20,52),Vector2(-39,47),Vector2(22,48),Vector2(55,21),Vector2(-11,73),Vector2(32,66)]
		for i in 720:
			var pt := Vector2(rng.randf_range(-98,98),rng.randf_range(-95,95))
			if pt.length()<64 or pt.length()>98: continue
			if absf(pt.x-8.)<10 and pt.y>50.: continue
			if pt.y>0. and absf(pt.y-64.+.006*pt.x*pt.x)<6.: continue
			var free := true
			for occupied: Vector2 in plots:
				if occupied.distance_squared_to(pt)<272.:
					free = false
					break
			if free: plots.append(pt)
			if plots.size()>=36: break
		var index := 0
		for tier in 4:
			while index < mini(plots.size(),[6,13,22,36][tier]):
				var at: Vector2 = plots[index]
				var tiled := rng.randf()<.58
				var angle := rng.randf_range(-13.,13.)-at.x*.41
				plan += _piece("hall" if tiled else "roof",at.x,at.y,angle,.30 if tiled else .84)
				index += 1
			svg += '<g transform="translate(%d %d)">'%[128+256*tier,128+256*row]+plan+'</g>'
	var image := Image.new()
	if image.load_svg_from_string(svg+'</svg>') != OK:
		push_error("Cannot rasterise Japanese court roofs")
		return null
	image.fix_alpha_edges()
	image.generate_mipmaps()
	return image
