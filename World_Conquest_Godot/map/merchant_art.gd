extends RefCounted
## Original overhead miniatures. The lower half of each tile is a loose
## sheet of sailcloth. The rig rotates and reefs it separately at each mast.
static var _texture: Texture2D
const PAINT := ["#246169","#343e55","#b4442b","#752d25"]
const LINE := ["#efb249","#c99054","#fbc55b","#e79e3e"]
const MARK := ["#b53921","#304365","#8f241f","#f0b343"]
const CLOTH := [
	["#fff3c9","#ebcf88","#b3783b"], ["#fffaf0","#eee3c5","#af8c6c"],
	["#fff4bc","#edbd72","#bb5730"], ["#ffbc74","#cb5833","#7b2219"]]
const OUTLINE := [
	"M-14-91 Q-35-71-37-22 L-36 46 -30 83 -23 92 H23 L30 83 36 46 37-22 Q35-71 14-91Z",
	"M0-101 Q-29-76-31-16 L-29 48 -22 89 H22 L29 48 31-16 Q29-76 0-101Z",
	"M-6-97 Q-38-69-37-8 L-33 64 -26 92 H26 L33 64 37-8 Q38-69 6-97Z",
	"M-10-99 Q-37-71-40-7 L-36 54 -30 91 H30 L36 54 40-7 Q37-71 10-99Z"]
const RIG := [
	"M-78 20 Q-4-48 72-15 L78 18 Q2-4-78 39Z",
	"M-74 25 Q-69-20-54-29 Q7-48 62-29 L76 25 Q0 5-74 25Z",
	"M-81 19 Q-36-38 65-32 L79 15 Q15-4-81 35Z",
	"M-85 25 Q-58-32 58-38 L84 17 Q22 3-85 36Z"]

static func _ship(k: int) -> String:
	var svg := '<g transform="translate(%d 128)" stroke-linejoin="round">' % (96+k*192)
	svg += '<path d="%s" transform="translate(4 5)" fill="#06242d" opacity=".62"/>' % OUTLINE[k]
	svg += '<path d="M-5 80 L-3 107 L4 107 L6 79" fill="#6d3e25" stroke="#38271b" stroke-width="2"/>'
	svg += '<path d="%s" fill="%s" stroke="#2d201e" stroke-width="5"/>' % [OUTLINE[k],PAINT[k]]
	svg += '<path d="%s" transform="scale(.915 .97)" fill="none" stroke="%s" stroke-width="3"/>' % [OUTLINE[k],LINE[k]]
	svg += '<path d="%s" transform="scale(.79 .90)" fill="url(#teak)" stroke="#512d1c" stroke-width="3"/>' % OUTLINE[k]
	for n in range(-65,76,6):
		var w := int((20. if k==1 else 24.)*(1.-maxf(0.,-n-26.)*.011))
		svg += '<path d="M-%d %dh%d" stroke="#60381f" stroke-width="1.25" opacity=".65"/>' % [w,n,2*w]
	for side in [-1,1]:
		svg += '<g transform="scale(%d 1)">' % side
		var beam := [34,28,33,36][k] as int
		svg += '<path d="M4-74 L%d-28 L%d 53 5 78 M0-26 L%d 44" fill="none" stroke="#563825" stroke-width="1.6"/>' % [beam,beam-2,beam]
		for y in range(-30,60,14):
			svg += '<path d="M%d %dh7" stroke="#fdd476" stroke-width="3"/>' % [beam-4,y]
		svg += '<path d="M8-66L20-54L13-54Z" fill="%s"/>' % LINE[k]
		# Lacquer, tightly lashed chests and bundled bales in the hold.
		for j in 4:
			var y := 10 + j*10
			svg += '<g transform="translate(5 %d)"><rect width="15" height="10" rx="3" fill="%s" stroke="#4a2d21" stroke-width="1.6"/><path d="M4 0v9m7-9v9" stroke="#ffe0a2" stroke-width="1.25"/></g>' % [y,["#bd7f3b","#cc9846","#875233","#ba6536"][(j+k)%4]]
		svg += '</g>'
	svg += '<path d="M-23 51H23L26 79H-26Z" fill="#482c1e" stroke="#2e2018" stroke-width="2"/>'
	svg += '<path d="M-23 47 Q0 52 23 47 L27 71 Q0 76-27 71Z" fill="%s" stroke="#3a241c" stroke-width="2"/>' % PAINT[k]
	svg += '<path d="M-21 49 Q-14 61-25 69 L0 74V51Z" fill="#fff3ba" opacity=".32"/>'
	svg += '<path d="M-25 49 Q0 54 25 49 M-28 71Q0 77 28 71 M0 50V74" fill="none" stroke="%s" stroke-width="3"/>' % LINE[k]
	svg += '<path d="M-13 81Q0 85 13 81 M-12-79Q0-76 12-79" fill="none" stroke="#fcce7c" stroke-width="2.5"/>'
	svg += '<path d="M-13 83V93M13 83V93" stroke="#3f271e" stroke-width="4"/>'
	# A helmsman and a deckhand in broad straw hats, seen from above.
	for place in [[-13,42],[10,77]]:
		svg += '<g transform="translate(%d %d)"><ellipse cy="1" rx="5.8" ry="3.3" fill="#222b32"/><circle r="4.3" fill="#ffda88" stroke="#5d351c" stroke-width="1"/><path d="M0-3L3 1L0 4Z" fill="#c28432"/></g>' % place
	svg += '<path d="M-16 82L-7 94M15 82L7 94M-9-67H8" stroke="#5f321b" stroke-width="1.8"/>'
	if k>=2:
		svg += '<path d="M-18-79Q0-66 18-79 L14-68H-14Z" fill="#c33821" stroke="#552514" stroke-width="1.5"/>'
		for x in [-12,12]:
			svg += '<circle cx="%d" cy="-74" r="4.3" fill="#ffefbd"/><circle cx="%d" cy="-74" r="2" fill="#192130"/>' % [x,x]
	svg += '</g><g transform="translate(%d 384)">' % (96+k*192)
	svg += '<path d="%s" fill="url(#s%d)" stroke="#592f20" stroke-width="3"/>' % [RIG[k], k]
	# Vary the panel seams and the battens with the rig.
	svg += '<g clip-path="url(#cloth%d)" fill="none">' % k
	if k==1:
		for x in range(-54,56,17):
			svg += '<path d="M%d-40l6 73" stroke="#916741" stroke-width="2"/><path d="M%d-40l6 73" stroke="#fffbdf" stroke-width="2.4"/>' % [x,x+3]
	else:
		for y in range(-33,47,11):
			svg += '<path d="M-84 %dQ-14 %d 85 %d" stroke="#5f2917" opacity=".68" stroke-width="2.8"/>' % [y+22,y-20,y-8]
			svg += '<path d="M-84 %dQ-14 %d 85 %d" stroke="#fff1b1" opacity=".7" stroke-width="1.6"/>' % [y+24,y-18,y-6]
	svg += '</g>'
	if k == 1:
		svg += '<circle cy="-11" r="12" fill="#293d53"/><path d="M-8-12H8M-8-7H8" stroke="#fff0bd" stroke-width="3"/>'
	elif k == 2:
		svg += '<path d="M-33-4L45-27L48-20L-35 3Z" fill="#b43622"/><circle cx="18" cy="-11" r="10" fill="#fde9b6" stroke="#9e2d17" stroke-width="3"/>'
	else:
		svg += '<path d="M9-9L20-20L31-9L20 2Z" fill="%s" stroke="#623022" stroke-width="1.5"/>' % MARK[k]
	svg += '<path d="M-78 28Q-11 0 79 15" fill="none" stroke="#492719" stroke-width="3.5"/>' if k!=1 else '<path d="M-81 25Q0 4 81 25" fill="none" stroke="#4d331f" stroke-width="4"/>'
	svg += '<circle cx="0" cy="11" r="4.3" fill="#efb55b" stroke="#42261a" stroke-width="2"/></g>'
	return svg

static func texture() -> Texture2D:
	if _texture: return _texture
	var source := '<svg xmlns="http://www.w3.org/2000/svg" width="1152" height="768" viewBox="0 0 768 512"><defs>'
	source += '<linearGradient id="teak"><stop stop-color="#71431e"/><stop offset=".35" stop-color="#d7984f"/><stop offset=".83" stop-color="#b1703b"/><stop offset="1" stop-color="#794026"/></linearGradient>'
	for k in 4:
		source += '<linearGradient id="s%d" x1="0" y1="0" x2=".28" y2="1"><stop stop-color="%s"/><stop offset=".43" stop-color="%s"/><stop offset=".74" stop-color="%s"/><stop offset="1" stop-color="%s"/></linearGradient>' % [k,CLOTH[k][1],CLOTH[k][0],CLOTH[k][1],CLOTH[k][2]]
		source += '<clipPath id="cloth%d"><path d="%s"/></clipPath>' % [k,RIG[k]]
	source += '</defs>'
	for k in 4: source += _ship(k)
	var image := Image.new()
	if image.load_svg_from_string(source+"</svg>")!=OK:
		push_error("Cannot load merchant ship artwork")
		return null
	image.fix_alpha_edges()
	image.generate_mipmaps()
	_texture = ImageTexture.create_from_image(image)
	return _texture
