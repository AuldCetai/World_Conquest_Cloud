extends VBoxContainer
## Read-only, compact province information. Main owns every action button below.
## The image stays bounded; only the text scrolls when the sidebar is short.

const Art = preload("res://ui/economy_style.gd")
const INK := Color("#292316")
const MUTED := Color("#685b41")
const PREVIEW_HEIGHT := 136
const ART_DIRECTORY := "res://assets/ui/terrain/"

static var _texture_cache: Dictionary = {}
static var _art_cache: Dictionary = {}
static var _asset_loads := 0

var _built := false
var _last_view: Dictionary = {}
var _last_message := ""
var _revision := 0
var _render_count := 0
var _image_path := ""
var _preview: PanelContainer
var _image: TextureRect
var _title: Label
var _empty: Label
var _scroll: ScrollContainer
var _body: VBoxContainer
var _stats: VBoxContainer
var _fields: Dictionary = {}
var _buildings: VBoxContainer
var _building_grid: GridContainer
var _building_rows: Dictionary = {}
var _jobs: VBoxContainer
var _job_rows: Dictionary = {}
var _cultures: VBoxContainer
var _culture_rows: Dictionary = {}
var _religions: VBoxContainer
var _religion_rows: Dictionary = {}


func show_province(view: Dictionary) -> void:
	_ensure_ui()
	if view == _last_view and not _last_view.is_empty():
		return
	var province: Dictionary = view.get("province", {})
	if not view.get("ok", true) or province.is_empty():
		clear_details(str(view.get("message", "Select a location on the map.")))
		return
	var prior: Dictionary = _last_view.get("province", {})
	var same_location := str(prior.get("id", prior.get("name", ""))) == str(province.get("id", province.get("name", "")))
	var position := _scroll.scroll_vertical if same_location else 0
	_last_view = view.duplicate(true)
	_last_message = ""
	_revision += 1
	_render_count += 1
	_empty.hide()
	_title.show()
	_scroll.show()
	_title.text = str(province.get("name", province.get("id", "Location")))
	_update_preview(province)
	var terrain := str(province.get("terrain", ""))
	var vegetation := str(province.get("vegetation", ""))
	_put("environment", terrain + (" · " + vegetation if not vegetation.is_empty() else ""))
	for key: String in ["region", "area", "owner", "controller", "market", "resource"]:
		_put(key, _text(province.get(key)))
	var inhabited := bool(province.get("habitable", not province.get("water", false)))
	_stats.visible = inhabited
	if inhabited:
		var urban: Variant = province.get("urban")
		var rural: Variant = province.get("rural")
		_put("urban", _number(urban))
		_put("rural", _number(rural))
		_put("population", _number(float(urban) + float(rural)) if _numeric(urban) and _numeric(rural) else "—")
		var development: Dictionary = province.get("development", {})
		for key: String in ["Agriculture", "Commerce", "Infrastructure"]:
			_put(key, _number(development.get(key)))
		_put("focus", _text(province.get("development_focus")))
		_put("unrest", _number(province.get("unrest"), 1))
		var economy: Dictionary = view.get("economy", {})
		for key: String in ["gross", "upkeep", "net"]:
			_put(key, _number(economy.get(key), 2))
		_sync_buildings(province.get("buildings", {}))
		_sync_jobs(view.get("jobs", {}))
		var demographics: Dictionary = province.get("demographics", {})
		_sync_parts(_cultures, _culture_rows, demographics.get("cultures", {}))
		_sync_parts(_religions, _religion_rows, demographics.get("religions", {}))
	else:
		_buildings.hide()
		_jobs.hide()
		_cultures.hide()
		_religions.hide()
	if is_inside_tree():
		_restore_scroll.call_deferred(position, _revision)
	else:
		_scroll.scroll_vertical = position


func clear_details(message: String = "Select a location on the map.") -> void:
	_ensure_ui()
	if _last_view.is_empty() and _last_message == message:
		return
	_last_view.clear()
	_last_message = message
	_revision += 1
	_preview.hide()
	_title.hide()
	_scroll.hide()
	_empty.text = message
	_empty.show()


func _ensure_ui() -> void:
	if _built:
		return
	_built = true
	add_theme_constant_override("separation", 4)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	_preview = PanelContainer.new()
	_preview.name = "TerrainPreview"
	_preview.clip_contents = true
	var frame := StyleBoxFlat.new()
	frame.bg_color = Color("#b9a98a")
	frame.border_color = Color("#f6edd6")
	frame.set_border_width_all(1)
	frame.set_corner_radius_all(3)
	frame.content_margin_left = 3
	frame.content_margin_right = 3
	frame.content_margin_top = 3
	frame.content_margin_bottom = 3
	_preview.add_theme_stylebox_override("panel", frame)
	add_child(_preview)
	_image = TextureRect.new()
	_image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_image.custom_minimum_size.y = PREVIEW_HEIGHT
	_image.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_preview.add_child(_image)
	_title = _label("", 22, true)
	_title.name = "ProvinceName"
	_title.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_title)
	_empty = _label("Select a location on the map.", 17)
	_empty.name = "EmptySelection"
	_empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_empty)
	_scroll = ScrollContainer.new()
	_scroll.name = "ProvinceTextScroll"
	_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	_scroll.custom_minimum_size.y = 72
	_scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
	_scroll.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	add_child(_scroll)
	_body = VBoxContainer.new()
	_body.name = "ProvinceFacts"
	_body.add_theme_constant_override("separation", 3)
	_body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_scroll.add_child(_body)
	var environment := _label("", 17)
	environment.name = "Environment"
	environment.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_child(environment)
	_fields["environment"] = environment
	_pair(_body, "Region", "region", "Area", "area")
	_pair(_body, "Owner", "owner", "Controller", "controller")
	_pair(_body, "Market", "market", "Trade good", "resource")
	_stats = VBoxContainer.new()
	_stats.add_theme_constant_override("separation", 2)
	_body.add_child(_stats)
	var population := HBoxContainer.new()
	population.add_theme_constant_override("separation", 12)
	_stats.add_child(population)
	_cell(population, "Population", "population", true)
	var split := VBoxContainer.new()
	split.add_theme_constant_override("separation", 0)
	split.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	population.add_child(split)
	var urban := HBoxContainer.new()
	split.add_child(urban)
	_cell(urban, "Urban", "urban", true)
	var rural := HBoxContainer.new()
	split.add_child(rural)
	_cell(rural, "Rural", "rural", true)
	_pair(_stats, "Agriculture", "Agriculture", "Commerce", "Commerce", true)
	_pair(_stats, "Infrastructure", "Infrastructure", "Unrest", "unrest", true)
	_pair(_stats, "Production", "gross", "Upkeep", "upkeep", true)
	_pair(_stats, "Net", "net", "Focus", "focus", false)
	_buildings = _group("Buildings", "development")
	_building_grid = GridContainer.new()
	_building_grid.columns = 2
	_building_grid.add_theme_constant_override("h_separation", 12)
	_building_grid.add_theme_constant_override("v_separation", 1)
	_buildings.add_child(_building_grid)
	_jobs = _group("Construction", "development")
	_cultures = _group("Cultures", "culture")
	_religions = _group("Religions")
	_preview.hide()
	_title.hide()
	_scroll.hide()


func _label(text: String, px: int = 16, bold: bool = false) -> Label:
	var label: Label = Art.label(text, px, INK, bold)
	label.add_theme_color_override("font_shadow_color", Color.TRANSPARENT)
	label.add_theme_constant_override("shadow_offset_x", 0)
	label.add_theme_constant_override("shadow_offset_y", 0)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label


func _pair(parent: VBoxContainer, title_a: String, key_a: String, title_b: String, key_b: String, numeric: bool = false) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	parent.add_child(row)
	_cell(row, title_a, key_a, numeric)
	_cell(row, title_b, key_b, numeric)


func _cell(parent: HBoxContainer, title: String, key: String, numeric: bool) -> void:
	var cell := HBoxContainer.new()
	cell.add_theme_constant_override("separation", 6)
	cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cell.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	parent.add_child(cell)
	cell.add_child(_label(title, 16, true))
	var value := _label("—", 16)
	value.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	value.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT if numeric else HORIZONTAL_ALIGNMENT_LEFT
	cell.add_child(value)
	_fields[key] = value


func _group(title: String, symbol: String = "") -> VBoxContainer:
	var group := VBoxContainer.new()
	group.add_theme_constant_override("separation", 1)
	_body.add_child(group)
	var heading := HBoxContainer.new()
	heading.add_theme_constant_override("separation", 6)
	group.add_child(heading)
	if not symbol.is_empty():
		var emblem: Control = Art.icon(symbol, 17)
		emblem.modulate = Color("#50401e")
		heading.add_child(emblem)
	var name := _label(title, 16, true)
	heading.add_child(name)
	return group


func _put(key: String, value: String) -> void:
	var label: Label = _fields[key]
	if label.text != value:
		label.text = value
	label.tooltip_text = value


func _sync_buildings(levels: Dictionary) -> void:
	var visible_count := 0
	var names := levels.keys()
	names.sort()
	for raw: Variant in names:
		var name := str(raw)
		if not _numeric(levels[name]) or float(levels[name]) <= 0.0:
			continue
		if not _building_rows.has(name):
			var row := HBoxContainer.new()
			row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			row.add_theme_constant_override("separation", 6)
			_building_grid.add_child(row)
			var caption := _label(name)
			caption.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			row.add_child(caption)
			var value := _label("")
			value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			row.add_child(value)
			_building_rows[name] = {"node": row, "value": value}
		var entry: Dictionary = _building_rows[name]
		(entry.node as Control).show()
		(entry.value as Label).text = _number(levels[name])
		_building_grid.move_child(entry.node, visible_count)
		visible_count += 1
	for name: String in _building_rows:
		if not levels.has(name) or not _numeric(levels[name]) or float(levels[name]) <= 0.0:
			(_building_rows[name].node as Control).hide()
	_buildings.visible = visible_count > 0


func _sync_jobs(jobs: Dictionary) -> void:
	var names := jobs.keys()
	names.sort()
	for index in names.size():
		var kind := str(names[index])
		if not jobs[kind] is Dictionary:
			continue
		var job: Dictionary = jobs[kind]
		if not _job_rows.has(kind):
			_job_rows[kind] = _named_row(_jobs, kind)
		var entry: Dictionary = _job_rows[kind]
		(entry.node as Control).show()
		(entry.value as Label).text = "%s/%s days" % [_number(job.get("progress")), _number(job.get("days", job.get("required_days")))]
		_jobs.move_child(entry.node, index + 1)
	for kind: String in _job_rows:
		if not jobs.has(kind):
			(_job_rows[kind].node as Control).hide()
	_jobs.visible = not jobs.is_empty()


func _sync_parts(group: VBoxContainer, cache: Dictionary, parts: Dictionary) -> void:
	var names := parts.keys()
	names.sort()
	for index in names.size():
		var name := str(names[index])
		if not cache.has(name):
			cache[name] = _named_row(group, name)
		var entry: Dictionary = cache[name]
		(entry.node as Control).show()
		(entry.value as Label).text = "%.1f%%" % float(parts[name]) if _numeric(parts[name]) else "—"
		group.move_child(entry.node, index + 1)
	for name: String in cache:
		if not parts.has(name):
			(cache[name].node as Control).hide()
	group.visible = not parts.is_empty()


func _named_row(parent: VBoxContainer, name: String) -> Dictionary:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var caption := _label(name)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	caption.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(caption)
	var value := _label("")
	value.custom_minimum_size.x = 64
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(value)
	return {"node": row, "value": value}


func _update_preview(province: Dictionary) -> void:
	var water := bool(province.get("water", false)) or str(province.get("continent", "")) in ["Ocean", "Sea Zone"]
	if water:
		_preview.hide()
		return
	var terrain := str(province.get("terrain", ""))
	var vegetation := str(province.get("vegetation", ""))
	var path := _terrain_art(terrain, vegetation)
	_preview.visible = not path.is_empty()
	if path != _image_path:
		_image_path = path
		_image.texture = _asset(path) if not path.is_empty() else null
	_image.tooltip_text = "%s · %s" % [terrain, vegetation]


static func _terrain_art(terrain: String, vegetation: String) -> String:
	var key := terrain + "|" + vegetation
	if _art_cache.has(key):
		return str(_art_cache[key])
	var land := terrain.strip_edges().to_lower().replace(" ", "-")
	var cover := vegetation.strip_edges().to_lower().replace(" ", "-")
	var candidates: Array[String] = []
	if not land.contains("/") and not land.contains("\\") and not cover.contains("/") and not cover.contains("\\") and not land.contains("..") and not cover.contains(".."):
		candidates.append(land + "-" + cover)
		if cover == "grassland": candidates.append(land + "-grasslands")
		if cover == "grasslands": candidates.append(land + "-grassland")
		var family := "highlands" if land in ["mountains", "highlands"] else "desert" if land == "desert" else "hills"
		candidates.append(family + "-" + cover)
		candidates.append(family + ("-grasslands" if family == "highlands" else "-grassland"))
	candidates.append("desert-none")
	var path := ""
	for candidate: String in candidates:
		var source := ART_DIRECTORY + candidate + ".png"
		if ResourceLoader.exists(source) or FileAccess.file_exists(source):
			path = source
			break
	if _art_cache.size() >= 64:
		_art_cache.erase(_art_cache.keys()[0])
	_art_cache[key] = path
	return path


static func _asset(path: String) -> Texture2D:
	if _texture_cache.has(path):
		return _texture_cache[path] as Texture2D
	var texture: Texture2D
	if ResourceLoader.exists(path):
		texture = load(path) as Texture2D
	if texture == null and FileAccess.file_exists(path):
		var image := Image.load_from_file(path)
		if image != null and not image.is_empty():
			texture = ImageTexture.create_from_image(image)
	if texture != null:
		_asset_loads += 1
		if _texture_cache.size() >= 12:
			_texture_cache.erase(_texture_cache.keys()[0])
	_texture_cache[path] = texture
	return texture


static func _numeric(value: Variant) -> bool:
	return value is int or value is float


static func _number(value: Variant, decimals: int = 0) -> String:
	if not _numeric(value):
		return "—"
	if decimals > 0:
		return ("%." + str(decimals) + "f") % float(value)
	var text := str(int(value))
	var grouped := ""
	for index in text.length():
		if index > 0 and (text.length() - index) % 3 == 0 and text[index - 1] != "-":
			grouped += " "
		grouped += text[index]
	return grouped


static func _text(value: Variant) -> String:
	return "—" if value == null or str(value).is_empty() else str(value)


func _restore_scroll(position: int, revision: int) -> void:
	if revision == _revision:
		_scroll.scroll_vertical = position


func get_debug_stats() -> Dictionary:
	return {"render_count": _render_count, "texture_loads": _asset_loads, "terrain_path": _image_path, "preview_height": _preview.size.y if _built else 0.0}
