extends MeshInstance2D
var motion_enabled := true
## Surveyed routes follow a single visible sea zone. A retained GPU batch draws
## the skiffs and their trailing ribbons; no frame-by-frame CPU work.
const Preview = preload("res://map/japan_closeup.gd")
const SITES := "res://data/scenarios/japan_1400/fishing.json"
const TRACKS := "res://data/scenarios/japan_1400/fishing_routes.bin"
const TRAIL_STEPS := 16
const HULL := '<path d="M50 41Q26 67 38 134L62 134Q74 67 50 41Z" fill="#573320" stroke="#38231d" stroke-width="2"/>'
const DECK := '<path d="M50 46Q31 72 40 130L60 130Q69 72 50 46Z" fill="#d39a55"/><path d="M50 53Q35 76 42 125H58Q65 78 50 53Z" fill="#81512c"/><path d="M43 69H57M40 77H60M40 85H60M40 94H60M40 103H60M41 113H59M41 120H59" stroke="#dbae72" stroke-width="3"/><path d="M38 132H62M48 124L57 144" stroke="#472b1c" stroke-width="3"/>'
const FISHER := '<ellipse cx="50" cy="111" rx="8" ry="6" fill="#253b41"/><circle cx="50" cy="109" r="6" fill="#e1ae60" stroke="#66462b" stroke-width="1.5"/><path d="M46 109L50 104L54 109Z" fill="#f3d795"/>'
const SAIL := '<path d="M50 56V112M27 89L73 85" stroke="#503423" stroke-width="3"/><path d="M27 89L74 85L69 65Q48 62 29 73Z" fill="#764127" opacity=".8"/><path d="M27 86L71 82L68 62Q48 59 28 69Z" fill="#fff0c8" stroke="#6b422c" stroke-width="1.7"/><path d="M28 82L70 78L71 82L27 86Z" fill="#cba974"/><path d="M36 66V83M45 64V82M54 62L55 81M63 63L64 80" stroke="#d8bb82" stroke-width="1.5"/><path d="M56 70H64V77H56Z" fill="#b85635"/>'
const OARS := '<path d="M21 112L44 92M79 112L56 92" stroke="#58361e" stroke-width="3.5"/><path d="M20 113L28 106M80 113L72 106" stroke="#e0b370" stroke-width="4"/>'
const NET := '<path d="M42 77H58V90H42Z" fill="#344e52"/><path d="M43 80H57M43 85H57M47 77V90M53 77V90" stroke="#b9c9ad" stroke-width="1.5"/>'
static var _boats: Texture2D
var use_default_sites := true
var spots := {}
var shown := {}
var _track_offsets := {}

func _init() -> void:
	name = "FishingCraft"
	visible = false
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var paint := ShaderMaterial.new()
	paint.shader = preload("res://map/japan_fishing.gdshader")
	material = paint

static func _atlas() -> Texture2D:
	if _boats != null: return _boats
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="450" height="270" viewBox="0 0 300 180">'
	for i in 3:
		svg += '<g transform="translate(%d 0)">' % (i * 100)
		svg += '<g transform="translate(2 3)" opacity=".55">' + HULL.replace("#573320","#0a3939") + '</g>'
		svg += HULL + DECK
		if i == 0:
			svg += SAIL
		elif i == 1:
			svg += OARS + NET
		else:
			svg += SAIL.replace("#fff0c8","#cf623d").replace("#d8bb82","#984327").replace("#b85635","#f9ddaf")
		svg += FISHER + "</g>"
	var pixels := Image.new()
	if pixels.load_svg_from_string(svg + "</svg>") != OK:
		push_error("Cannot draw the Japanese fishing boat atlas")
		return null
	pixels.generate_mipmaps()
	_boats = ImageTexture.create_from_image(pixels)
	return _boats

const ROW_BYTES := 97 * 8

func _base_tracks() -> PackedByteArray:
	# If the original anchor chart is edited or the optional pack is missing,
	# keep the original anchored craft instead of following incorrect paths.
	if not FileAccess.file_exists(TRACKS): return PackedByteArray()
	var src := FileAccess.open(TRACKS,FileAccess.READ)
	if src == null or src.get_length() < 40: return PackedByteArray()
	if src.get_buffer(4).get_string_from_ascii() != "JFS1": return PackedByteArray()
	# Check the same chart on Windows and LF-only checkouts.
	var digest := FileAccess.get_file_as_string(SITES).replace("\r\n","\n").sha256_text()
	if src.get_buffer(32).hex_encode() != digest: return PackedByteArray()
	var rows := src.get_32()
	var count := 0
	var offsets := {}
	for pid: String in spots:
		offsets[pid] = count
		count += spots[pid].size()
	if rows != count or rows < 1 or rows > 4096 or src.get_length() != 40 + rows * ROW_BYTES:
		return PackedByteArray()
	_track_offsets = offsets
	return src.get_buffer(rows * ROW_BYTES)

func _load_tracks(data) -> void:
	# All regions share the original one-texture draw. Each port carries its
	# own rows, so JSON ordering cannot scramble another region's routes.
	var bytes := _base_tracks()
	var rows := bytes.size() / ROW_BYTES
	for region: Dictionary in data.modules:
		var sites: Dictionary = region.get("fishing_sites", {})
		var routes: Dictionary = region.get("fishing_tracks", {})
		for pid: String in sites:
			if spots.has(pid) or not data.provinces.has(pid): continue
			var options: Array = sites[pid]
			if options.is_empty() or options.size() > 3 or rows + options.size() > 4096: continue
			var block := Marshalls.base64_to_raw(str(routes.get(pid,"")))
			if block.size() != options.size() * ROW_BYTES: continue
			spots[pid] = options
			_track_offsets[pid] = rows
			bytes.append_array(block)
			rows += options.size()
	if rows == 0: return
	var img := Image.create_from_data(97, rows, false, Image.FORMAT_RGF, bytes)
	if img == null or img.is_empty(): return
	material.set_shader_parameter("waypoints",ImageTexture.create_from_image(img))

func refresh(data, levels: Dictionary) -> void:
	if use_default_sites and not levels.is_empty() and spots.is_empty():
		if FileAccess.file_exists(SITES):
			var chart: Dictionary = data._read_json(SITES)
			if chart.get("schema") == 1: spots = chart.get("sites",{})
		_load_tracks(data)
	var next := {}
	for pid: String in levels:
		if int(data.visibility.get(pid,0)) != 2: continue
		var options: Array = spots.get(pid,[])
		var count := 0
		# Open the first surveyed anchorage as soon as the landing is built.
		const thresholds := [1, 3, 9]
		for i in options.size():
			if levels[pid] >= thresholds[i] and int(data.visibility.get(options[i][3],0)) == 2:
				count |= 1 << i
		if count: next[pid] = count
	if shown == next: return
	shown = next
	mesh = null
	if shown.is_empty(): return
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	for pid: String in shown:
		for i in spots[pid].size():
			if not (int(shown[pid]) & (1 << i)): continue
			var spot: Array = spots[pid][i]
			var center := Vector2(spot[0],spot[1])
			var phase := float(hash(center) % 251)/251.
			var tint := Color(float(spot[2])/TAU,phase,i*.5,1.)
			var base := vertices.size()
			# UV.y reserves 32 values per track: 0/1 for hull, 2..18 for trail.
			var encoded := 0
			if _track_offsets.has(pid):
				encoded = 32 * (int(_track_offsets[pid]) + i + 1)
				for step in TRAIL_STEPS + 1:
					for side in 2:
						vertices.append(center)
						uvs.append(Vector2(side,encoded + step + 2))
						colors.append(tint)
					if step < TRAIL_STEPS:
						indices.append_array(PackedInt32Array([base,base+1,base+2,base+1,base+3,base+2]))
						base += 2
				base = vertices.size()
			for corner in [Vector2.ZERO,Vector2.RIGHT,Vector2.ONE,Vector2.DOWN]:
				vertices.append(center)
				uvs.append(corner + Vector2(0,encoded))
				colors.append(tint)
			indices.append_array(PackedInt32Array([base,base+1,base+2,base+2,base+3,base]))
	var arrays := []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var batch := ArrayMesh.new()
	batch.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	# Vertices carry anchor points. The shader expands each into a rotating quad.
	batch.custom_aabb = batch.get_aabb().grow(26.0)
	mesh = batch

func set_zoom(zoom: float) -> void:
	var opacity := smoothstep(7.,11.,Preview.visual_zoom(zoom)) if Preview.enabled else 0.
	visible = motion_enabled and opacity > .001 and mesh != null
	if visible and texture == null: texture = _atlas()
	self_modulate = Color(1.,1.,1.,opacity)
