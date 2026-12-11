extends VBoxContainer
## Setup-only baked images and a CPU ID raster. No live map or simulation.
signal nation_chosen(tag: String)
const Native = preload("res://ui/native_campaign.gd")
var catalog: Dictionary
var preview: Dictionary
var selected := ""
var map: Control
var caption: Label
var play: Button
var mode := "political"
var texture: Texture2D
var picks: Image
var prefix: String
var zoom := 2.0
var center := Vector2(0.5, 0.5)
var _dragging := false
var _moved := 0.0
var point := Vector2(-1, -1)

func configure(host: Control, entry: Dictionary, data: Dictionary) -> void:
	catalog = data
	prefix = "res://assets/campaign_previews/" + str(entry.id) + "/"
	preview = Native.read_json(prefix + "index.json")
	custom_minimum_size = Vector2(900, 460)
	if preview.is_empty(): host._label(self, "Setup preview missing. Run tools/prepare_campaign_previews.py."); return
	var hash := FileAccess.get_sha256(entry.map)
	if preview.get("map_sha256", "") != hash or preview.get("polygons_sha256", "") != FileAccess.get_sha256(entry.polygons):
		host._label(self, "Setup preview is out of date. Rebuild it with tools/prepare_campaign_previews.py.")
		return
	picks = Image.load_from_file(ProjectSettings.globalize_path(prefix + "pick.png"))
	var bar := HBoxContainer.new()
	add_child(bar)
	for key: String in ["political", "terrain", "religious", "trade"]:
		host._button(bar, key.capitalize(), func(): _mode(key))
	map = Control.new()
	map.name = "NationSelectionMap"
	map.custom_minimum_size = Vector2(880, 360)
	map.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map.mouse_filter = Control.MOUSE_FILTER_STOP
	map.clip_contents = true
	add_child(map)
	map.draw.connect(_draw_map)
	map.gui_input.connect(_pick)
	map.resized.connect(map.queue_redraw)
	caption = host._label(self, "Click an inhabited province to choose its nation. Neutral and impassable land cannot be selected.")
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	play = host._button(self, "Play selected nation", func(): nation_chosen.emit(selected))
	play.disabled = true
	for action: String in ["-", "+", "Fit"]:
		host._button(bar, action, func():
			zoom = 1.0 if action == "Fit" else clampf(zoom * (1.3 if action == "+" else 1.0/1.3), 1.0, 6.0)
			if action == "Fit": center = Vector2(0.5,0.5)
			map.queue_redraw())
	if host.country_menu.selected >= 0:
		var tag: String = host.country_menu.get_item_metadata(host.country_menu.selected).tag
		var capital: String = catalog.countries[tag].get("capital", "")
		if catalog.provinces.has(capital):
			var p: Dictionary = catalog.provinces[capital]; center = Vector2(float(p.x)/catalog.width, float(p.y)/catalog.height)
	_mode("political")

func _mode(value: String) -> void:
	mode = value
	texture = load(prefix + mode + ".png") as Texture2D
	if is_instance_valid(map): map.queue_redraw()

func map_rect() -> Rect2:
	if texture == null or not is_instance_valid(map): return Rect2()
	var scale := minf(map.size.x / texture.get_width(), map.size.y / texture.get_height())
	var extent := texture.get_size() * scale * zoom
	var view_center := center
	for axis in 2:
		var margin := minf(0.5,map.size[axis]/(2*extent[axis]))
		view_center[axis] = clampf(view_center[axis],margin,1-margin)
	return Rect2(map.size / 2 - view_center * extent, extent)

func _draw_map() -> void:
	map.draw_rect(Rect2(Vector2.ZERO, map.size), Color("#193443"))
	if texture != null: map.draw_texture_rect(texture, map_rect(), false)
	if point.x >= 0:
		var pos := map_rect().position + point * map_rect().size
		map.draw_circle(pos, 5, Color("#f2d472"))
		map.draw_arc(pos, 7, 0, TAU, 24, Color.WHITE, 2, true)

func choose_at(position: Vector2) -> String:
	var rect := map_rect()
	if picks == null or not Rect2(Vector2.ZERO,map.size).has_point(position) or not rect.has_point(position): return ""
	var uv := (position - rect.position) / rect.size
	var pixel := picks.get_pixel(clampi(int(uv.x * picks.get_width()), 0, picks.get_width()-1), clampi(int(uv.y * picks.get_height()), 0, picks.get_height()-1))
	var index := pixel.r8 + pixel.g8 * 256 + pixel.b8 * 65536
	if index <= 0 or index >= preview.locations.size() or preview.locations[index] == null: return ""
	var row: Dictionary = preview.locations[index]
	var tag := str(row.owner)
	var province: Dictionary = catalog.provinces[row.province]
	if tag == "Neutral" or province.get("impassable", false) or not catalog.countries.get(tag, {}).get("playable", true): return ""
	selected = tag; point = uv
	caption.text = "%s — %s (%s)" % [catalog.countries[tag].get("name", tag), row.name, tag]
	play.text = "Play as " + str(catalog.countries[tag].get("short_name", tag))
	play.disabled = false
	map.queue_redraw()
	return tag

func _pick(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			var uv: Vector2 = (event.position-map_rect().position)/map_rect().size
			zoom = clampf(zoom*(1.2 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0/1.2),1.0,6.0)
			center = (uv-(event.position-map.size/2)/map_rect().size).clamp(Vector2.ZERO,Vector2.ONE)
			map.queue_redraw()
		elif event.button_index in [MOUSE_BUTTON_LEFT,MOUSE_BUTTON_RIGHT,MOUSE_BUTTON_MIDDLE]:
			_dragging = event.pressed
			if event.pressed: _moved = 0
			elif _moved < 5 and event.button_index == MOUSE_BUTTON_LEFT: choose_at(event.position)
		map.accept_event()
	elif event is InputEventMouseMotion and _dragging:
		_moved += event.relative.length()
		center = (center-event.relative/map_rect().size).clamp(Vector2.ZERO,Vector2.ONE)
		map.queue_redraw(); map.accept_event()
