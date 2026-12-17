extends RefCounted
## Korean market roads, facing local +X. Rows are ox carts, pack animals and
## porters with wooden carrying frames (jige). Lower half is the other stride.
## A single lazy 640 x 576 sheet, shared even when a campaign is reloaded.
static var _texture: ImageTexture

const ART := """<defs>
<radialGradient id="jar" cx=".35" cy=".29" r=".72">
<stop offset="0" stop-color="#cdf0dd"/><stop offset=".58" stop-color="#76b1a3"/><stop offset="1" stop-color="#29524a"/>
</radialGradient>
<radialGradient id="straw" cx=".33" cy=".33" r=".75">
<stop offset="0" stop-color="#fff5bf"/><stop offset=".58" stop-color="#efc264"/><stop offset="1" stop-color="#a56a2f"/>
</radialGradient>
<g id="hat">
<circle cy="3" r="22" fill="#261b15" opacity=".55"/>
<circle r="21" fill="url(#straw)" stroke="#452e1e" stroke-width="3"/>
<path d="M-19 0H19M0-19V19M-13 13L13-13M-13-13L13 13" fill="none" stroke="#99632c" stroke-width="1.7" opacity=".58"/>
<path d="M-17 1A17 17 0 0 1 11-13" stroke="#fff1b1" stroke-width="3" fill="none"/>
<circle r="6" fill="#8d5223"/><circle cx="-1" cy="-1" r="4" fill="#f3d880"/>
</g>
<g id="oxhead">
<path d="M4-10L-7-21L-10-15L1-6V6L-10 15L-7 21L4 10" fill="#9c5028" stroke="#3b241b" stroke-width="3"/>
<path d="M-5-7Q13-22 23-10L31-6V6L23 10Q11 20-5 7" fill="#b56634" stroke="#43241b" stroke-width="3"/>
<path d="M7-11Q6-20 21-26Q14-19 15-10M7 11Q6 20 21 26Q14 19 15 10" fill="#fff0bd" stroke="#37261d" stroke-width="2.7"/>
<path d="M-2-2L25-5V1L-2 2" fill="#df9950"/>
<path d="M24-8L32-6L33 5L24 8Z" fill="#47271a"/>
<path d="M18-9V9" stroke="#d73120" stroke-width="4"/>
</g>
<g id="horsehead">
<path d="M0-9L-4-18L6-14L9-9Q14-13 32-5V5Q14 13 9 9L6 14L-4 18L0 9Z" fill="#71341f" stroke="#321e18" stroke-width="3"/>
<path d="M-6 0H6" stroke="#291d19" stroke-width="7"/>
<path d="M7-3L26-1L19 3H7Z" fill="#fff0bb"/>
<path d="M27-6V6" stroke="#341f19" stroke-width="7"/>
<path d="M12-9L9 9M22-7V7" stroke="#e9b65b" stroke-width="3"/>
</g>
<g id="rice">
<path d="M-19-24Q0-29 19-24Q23-14 20 0Q24 11 19 24Q0 29-19 24Q-24 13-21 0Q-25-10-19-24Z" fill="#e2bb79" stroke="#5b381d" stroke-width="3"/>
<path d="M-17-20L15-20L17-8L-17-3ZM-17 4L15 4L16 17L-17 20Z" fill="#fff1c1"/>
<path d="M-21 0H21M-10-25V25M10-25V25" fill="none" stroke="#92562a" stroke-width="3.3"/>
<path d="M-21-19L-20-4M-21 4L-20 18" stroke="#fff5d5" stroke-width="3"/>
</g>
<g id="pot">
<circle r="11.8" fill="url(#jar)" stroke="#25342c" stroke-width="2.6"/>
<circle r="5" fill="#17392f" stroke="#bfdec1" stroke-width="2"/>
<path d="M-8-3Q-7-8-2-9" stroke="#f7ffe5" stroke-width="2.5" fill="none"/>
</g>
<g id="pots">
<path d="M-23-23H23V23H-23Z" fill="#a77138" stroke="#442816" stroke-width="3"/>
<use href="#pot" x="-11" y="-12"/><use href="#pot" x="11" y="-12"/>
<use href="#pot" x="-11" y="12"/><use href="#pot" x="11" y="12"/>
</g>
<g id="strawload">
<path d="M-22-21Q0-31 22-21V21Q0 31-22 21Z" fill="url(#straw)" stroke="#552e18" stroke-width="3"/>
<path d="M-19-15H19M-19-8H19M-19 0H19M-19 8H19M-19 15H19" stroke="#885220" stroke-width="2" opacity=".78"/>
<path d="M-13-24V24M13-24V24" stroke="#65301a" stroke-width="5"/>
<path d="M-10-24V24M16-23V23" stroke="#fff1bc" stroke-width="2"/>
</g>
<g id="silk">
<path d="M-24-20H24V22H-24Z" fill="#32251c" stroke="#49231e" stroke-width="4"/>
<rect x="-24" y="-23" width="48" height="15" rx="4" fill="#b43a2b"/>
<rect x="-24" y="-6" width="48" height="14" rx="4" fill="#265580"/>
<rect x="-24" y="10" width="48" height="14" rx="4" fill="#d55a33"/>
<path d="M-22-20H22M-22-3H22M-22 13H22" stroke="#fff1c6" stroke-width="3" opacity=".72"/>
<path d="M-13-24V24M13-24V24" stroke="#f3ce78" stroke-width="4"/>
</g>
<g id="cart">
<path d="M58-18L113-12M58 18L113 12" stroke="#402519" stroke-width="6" fill="none"/>
<path d="M58-18L113-12M58 18L113 12" stroke="#e1ae62" stroke-width="2" fill="none"/>
<path d="M22-34H62V34H22Z" fill="#261b15"/>
<path d="M23-32H61M23 32H61" stroke="#955325" stroke-width="4"/>
<path d="M12-27H72V27H12Z" stroke="#452b1a" stroke-width="3" fill="#b87b42"/>
<path d="M15-23H69M15 23H69" stroke="#efbd72" stroke-width="3"/>
</g>
<g id="foot">
<path d="M-4-8L6-6L10 0L6 6L-4 8L-10 3V-5Z" fill="#513224" stroke="#311e18" stroke-width="3"/>
<path d="M4-5H10V4H4" fill="#211915"/>
</g>
</defs>"""

const GOODS := ["rice","pots","strawload","silk"]
const GARMENTS := ["#26567c","#b2482c","#27655c","#e8e2c2"]

static func _use(id: String, x: int = 0, y: int = 0) -> String:
	return '<use href="#%s" x="%d" y="%d"/>' % [id, x, y]

static func _animal(ox: bool, gait: int, hitched: bool) -> String:
	var s := ""
	for side in [-1,1]:
		s += _use("foot",-23+8*gait*side,side*16)
		s += _use("foot",22-8*gait*side,side*15)
	if not hitched:
		s += '<path d="M-24 0Q-44 4-50 %dL-61 %dL-52 2L-58-5Q-42 0-23-6" fill="#321e18"/>' % [gait*6,gait*8]
	s += '<path d="M-41 0Q-40-21-16-18Q-1-15 17-17Q33-16 42 0Q33 16 17 17Q-1 15-16 18Q-40 21-41 0Z" fill="%s" stroke="#372118" stroke-width="3"/>' % ("#ae592a" if ox else "#7c3927")
	s += '<path d="M-37-4Q-32-18-14-13L25-10Q-3-7-12-9Q-25-11-37-4" fill="#f3ae5c"/>'
	s += '<path d="M-28 1L24-1L42 1" stroke="#392019" stroke-width="5"/>'
	s += _use("oxhead" if ox else "horsehead",30,gait*2)
	s += '<path d="M17-17V17" stroke="#392418" stroke-width="8"/><path d="M16-17V17" stroke="#efc774" stroke-width="4"/>'
	return s

static func _wagon(variant: int, gait: int) -> String:
	var s := '<ellipse cx="46" cy="5" rx="38" ry="33" fill="#22180f" opacity=".49"/><ellipse cx="108" cy="5" rx="40" ry="17" fill="#22180f" opacity=".52"/>'
	s += _use("cart")
	s += '<g transform="translate(104 0) scale(.67)">'+_animal(true,gait,true)+'</g>'
	s += _use(GOODS[variant],42)
	s += '<path d="M115-16V16" stroke="#462a1a" stroke-width="6"/><path d="M114-16V16" stroke="#f4c161" stroke-width="3"/>'
	return s

static func _pack(variant: int, gait: int) -> String:
	var s := '<g transform="translate(78 0) scale(1.05)"><ellipse cx="4" cy="5" rx="53" ry="23" fill="#211711" opacity=".53"/>'
	s += _animal(variant==2,gait,false)
	s += '<rect x="-23" y="-27" width="36" height="54" rx="7" stroke="#361d15" stroke-width="3" fill="%s"/>' % GARMENTS[variant]
	for side in [-1,1]:
		s += '<g transform="translate(-6 %d) rotate(90) scale(.49 .73)">' % (side*19)
		s += _use(GOODS[variant])+'</g>'
	s += '<path d="M-18 0H9M-6-10V10" stroke="#462518" stroke-width="6"/><path d="M-18 0H9M-6-10V10" stroke="#efbc66" stroke-width="3"/>'
	return s+'</g>'

static func _porter(variant: int, gait: int) -> String:
	var s := '<g transform="translate(80 0)"><ellipse cx="2" cy="4" rx="51" ry="31" fill="#20180e" opacity=".51"/>'
	for side in [-1,1]:
		s += _use("foot",2+gait*side*20,side*14)
		s += '<rect x="%d" y="%d" width="40" height="15" rx="7" fill="%s" stroke="#35271f" stroke-width="3"/>' % [-9-side*gait*7,side*23-7,GARMENTS[variant]]
		s += '<circle cx="%d" cy="%d" r="5" fill="#f6bd78" stroke="#482619" stroke-width="2"/>' % [31-side*gait*7,side*23]
	# The front walker has lighter baggage and carries a long walking staff.
	if variant == 0:
		s += '<path d="M4 35L56 17" stroke="#553313" stroke-width="5"/><path d="M4 34L56 16" stroke="#f4cf74" stroke-width="2"/>'
	s += '<rect x="-35" y="-20" width="62" height="40" rx="10" fill="%s" stroke="#3e2b1d" stroke-width="3"/>' % GARMENTS[variant]
	s += '<path d="M-51-20L-2-13M-51 20L-2 13" stroke="#422614" stroke-width="7"/><path d="M-51-20L-2-13M-51 20L-2 13" stroke="#da9f4f" stroke-width="3"/>'
	s += '<g transform="translate(-25 0) scale(.81 .95)">'+_use(GOODS[variant])+'</g>'
	s += _use("hat",14,gait*2)
	return s+'</g>'

static func texture() -> Texture2D:
	if _texture != null: return _texture
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="640" height="576" viewBox="0 0 640 576">'+ART
	for frame in 2:
		var gait := 1 if frame == 0 else -1
		for col in 4:
			var parts := [_wagon(col,gait), _pack(col,gait), _porter(col,gait)]
			for row in 3:
				svg += '<g transform="translate(%d %d)">' % [160*col,96*(row+3*frame)+48] + parts[row] + '</g>'
	var sheet := Image.new()
	if sheet.load_svg_from_string(svg+'</svg>') != OK:
		push_error("Cannot rasterise the Korean caravan atlas")
		return null
	sheet.fix_alpha_edges()
	sheet.generate_mipmaps()
	_texture = ImageTexture.create_from_image(sheet)
	return _texture
