extends VBoxContainer
## Setup-only baked images and a CPU ID raster. No live map or simulation.
signal nation_chosen(tag: String)
const Native = preload("res://ui/native_campaign.gd")
const SceneryValidator = preload("res://map/scenery_cache_validator.gd")
const EconomyStyle = preload("res://ui/economy_style.gd")
const DEFAULT_ZOOM := 4.0
const MapData = preload("res://map/map_data.gd")
var maximum_zoom := 16.0
const PROVINCE_ZOOM := 6.0
const MapModes = preload("res://map/map_modes.gd")
const MODES := MapModes.ATLAS_KEYS
const NEUTRAL_TAGS := ["", "Neutral", "neutral", "NEU", "---"]
var catalog: Dictionary
var household_traditions: Dictionary = {}
var preview: Dictionary
var selected := ""
var map: Control
var caption: Label
var preview_notice: Label
var play: Button
var country_search: LineEdit
var country_list: OptionButton
var region_selector: OptionButton
var country_tags: Array[String] = []
var mode := "political"
var _mode_buttons := {}
var _zoom_display: Label
var _zoom_controls: Array[Button] = []
var texture: Texture2D
var picks: Image
var prefix: String
var zoom := DEFAULT_ZOOM
var center := Vector2(0.5, 0.5)
var _dragging := false
var _drag_button := 0
var _moved := 0.0
var point := Vector2(-1, -1)
var atlas_labels: RefCounted
var province_borders: Texture2D
var _border_image_read := false
var _label_map_rect := Rect2()

# The start atlas covers selectable land. New offshore campaign sectors can
# extend beyond its baked image, ID raster and normalised label sites.
func _atlas_bounds() -> Rect2:
	var raw: Variant = preview.get("world_rect",catalog.get("world_rect",[0,0,catalog.get("width",0),catalog.get("height",0)]))
	if not raw is Array or raw.size()!=4: return Rect2()
	for value in raw:
		if (not value is float and not value is int) or not is_finite(value): return Rect2()
	return Rect2(raw[0],raw[1],raw[2],raw[3])

func _preview_matches(entry: Dictionary) -> bool:
	if not _atlas_bounds().has_area(): return false
	# Match the cache preflight, including the single final LF/CRLF difference
	# on v289 polygons_current.json. All other changes still reject the preview.
	var validator := SceneryValidator.new()
	if preview.is_empty() or (preview.get("selector_basis",{})!=_selector_basis() if preview.has("selector_basis") else not validator.matches_hash(entry.map, preview.get("map_sha256", ""))):
		return false
	if not validator.matches_hash(entry.polygons, preview.get("polygons_sha256", "")):
		return false
	for region: Dictionary in catalog.get("region_modules", []):
		var path := str(region.get("geometry", ""))
		if path.is_empty() or not validator.matches_hash(path, region.get("sha256", "")):
			return false
	return true

func _selector_basis() -> Dictionary:
	var result: Dictionary={"provinces":{},"countries":{},"world_rect":catalog.get("world_rect",[0,0,catalog.get("width",0),catalog.get("height",0)])}
	for id: String in catalog.provinces:
		var p: Dictionary=catalog.provinces[id]
		var row: Dictionary={"religions":p.get("demographics",{}).get("religions",{})}
		for key: String in ["owner","name","x","y","terrain","resource","water","habitable","impassable"]:
			if p.has(key):row[key]=p[key]
		result.provinces[id]=row
	for id: String in catalog.countries:
		var c: Dictionary=catalog.countries[id];var row: Dictionary={}
		for key: String in ["name","short_name","color","capital","capital_province","region_pack","playable"]:
			if c.has(key):row[key]=c[key]
		result.countries[id]=row
	return result

func _province_uv(province: Dictionary) -> Vector2:
	# World coordinates can be negative. Only normalized points enter the atlas.
	var bounds := _atlas_bounds()
	if not bounds.has_area(): return Vector2(-1,-1)
	return (Vector2(province.x, province.y) - bounds.position) / bounds.size

static func playable_tags(data: Dictionary) -> Array[String]:
	var active: Dictionary = {}
	for province: Dictionary in data.get("provinces", {}).values():
		var tag := str(province.get("owner", "Neutral"))
		if tag not in NEUTRAL_TAGS and province.get("habitable", false) and not province.get("water", false) and str(province.get("terrain", "")) not in ["Ocean", "Sea Zone"] and not province.get("impassable", false):
			if data.get("countries", {}).has(tag) and data.countries[tag].get("playable", true): active[tag] = true
	var result: Array[String] = []
	for tag: String in active: result.append(tag)
	result.sort_custom(func(a: String, b: String):
		var comparison := str(data.countries[a].get("name", a)).naturalnocasecmp_to(str(data.countries[b].get("name", b)))
		return a < b if comparison == 0 else comparison < 0)
	return result

func configure(host: Control, entry: Dictionary, data: Dictionary) -> void:
	name="NationPicker"
	catalog = data
	maximum_zoom = MapData.max_zoom_for(str(entry.id))
	country_tags = playable_tags(data)
	if entry.id=="japan_1400": household_traditions=Native.invoke("clan_origins",{"tags":country_tags}).get("entries",{})
	prefix = "res://Assets/campaign_previews/" + str(entry.id) + "/"
	preview = Native.read_json(prefix + "index.json")
	preload("res://ui/campaign_options.gd").add_selectors(host,self)
	add_theme_constant_override("separation", 8)
	if _preview_matches(entry):
		picks = Image.load_from_file(ProjectSettings.globalize_path(prefix + "pick.png"))
		if entry.id == "japan_1400" and preview.has("label_sites") and picks != null:
			atlas_labels = preload("res://ui/nation_map_labels.gd").new()
			zoom = 1.0
	else:
		preview = {}
	var bar := HBoxContainer.new()
	add_child(bar)
	var group := ButtonGroup.new()
	for key: String in MODES:
		var tab: Button = host._button(bar, MapModes.ATLAS[key], _mode.bind(key))
		tab.toggle_mode = true
		tab.button_group = group
		tab.tooltip_text = "Map view: " + str(MapModes.ATLAS[key])
		_mode_buttons[key] = tab
	bar.add_child(VSeparator.new())
	for action: String in ["−", "+", "Fit"]:
		var control: Button = host._button(bar, action, func():
			if action == "Fit":
				region_selector.select(0)
				zoom = 1.0; center = Vector2(0.5, 0.5); map.queue_redraw()
			else: zoom_at(map.size / 2.0, 1.3 if action == "+" else 1.0 / 1.3))
		control.custom_minimum_size.x = 40
		control.tooltip_text = {"−":"Zoom out", "+":"Zoom in", "Fit":"Show the entire atlas"}[action]
		_zoom_controls.append(control)
		if action == "−":
			_zoom_display = host._label(bar)
			_zoom_display.custom_minimum_size.x = 62
			_zoom_display.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			_zoom_display.add_theme_font_size_override("font_size", 16)
	bar.add_child(VSeparator.new())
	region_selector=OptionButton.new()
	region_selector.name="AtlasRegionSelector"
	region_selector.fit_to_longest_item = false
	region_selector.clip_text = true
	region_selector.custom_minimum_size.x = 160
	region_selector.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	region_selector.get_popup().max_size.y=360
	region_selector.tooltip_text="Choose an area to focus the atlas."
	bar.add_child(region_selector)
	region_selector.add_item("Entire atlas")
	region_selector.set_item_metadata(0,[])
	if catalog.countries.has("JMNG"):_add_region("Japan",[0.,0.,3000.,2400.])
	for module: Dictionary in catalog.get("region_modules",[]):
		for region: Dictionary in module.get("charts",[module]):
			if region.get("focus",[]).size()==4:_add_region(str(region.label),region.focus)
	if catalog.has("southern_expansion_version"):
		# Use the same projected bounds as the campaign, including the
		# western and eastern chart margins on either side of the date line.
		_add_region("Bengal and the Himalayas", [-7600.,1450.,-4300.,3960.])
		_add_region("Inner Asian passes", [-7600.,-1060.,-4110.,1690.])
		_add_region("Mainland Southeast Asia", [-6720.,3170.,-2860.,6260.])
		_add_region("Malay Peninsula and Sumatra", [-5930.,5490.,-3630.,7880.])
		_add_region("Borneo, Java and the Spice Islands", [-3980.,5720.,920.,8510.])
		_add_region("New Guinea", [490.,6800.,4760.,8580.])
		_add_region("Australia and Tasmania", [-2750.,8340.,4380.,13490.])
		_add_region("Aotearoa", [6200.,11620.,8590.,14060.])
		_add_region("Pacific Islands", [3710.,5160.,13290.,10550.])
		_add_region("Hawaiian Islands", [11850.,3140.,13190.,4140.])
		_add_region("Alaska and the Aleutians", [7640.,-4130.,14000.,-240.])
	region_selector.item_selected.connect(_region_selected)
	map = Control.new()
	map.name = "NationSelectionMap"
	_resize_atlas()
	host.get_window().size_changed.connect(_resize_atlas)
	map.size_flags_vertical = Control.SIZE_EXPAND_FILL
	map.mouse_filter = Control.MOUSE_FILTER_STOP
	if atlas_labels: map.texture_filter=CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	map.clip_contents = true
	map.tooltip_text = "Scroll to zoom. Drag to pan. Click land or use the complete country list below."
	if atlas_labels: map.tooltip_text = "Click a country or its name. Scroll to zoom, drag to pan, or use Fit for the entire map."
	add_child(map)
	map.draw.connect(_draw_map)
	map.gui_input.connect(_pick)
	map.resized.connect(map.queue_redraw)
	preview_notice = host._label(self, "The atlas is unavailable. Choose a nation from the list.")
	preview_notice.name = "PreviewStatus"
	preview_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	preview_notice.visible = false
	var countries := HBoxContainer.new()
	countries.add_theme_constant_override("separation", 8)
	add_child(countries)
	country_search = LineEdit.new()
	country_search.name = "NationSearch"
	country_search.placeholder_text = "Country, region, capital or tag"
	country_search.custom_minimum_size.x = 280
	country_search.clear_button_enabled = true
	country_search.tooltip_text = "Search by country, region, culture, capital or tag. Press Enter to select a single match."
	country_search.add_theme_stylebox_override("normal", host._style("#f6e8ca", "#8d6934", 6))
	country_search.add_theme_color_override("font_color", Color("#262016"))
	country_search.add_theme_color_override("font_placeholder_color", Color("#62523d"))
	country_search.add_theme_color_override("caret_color", Color("#262016"))
	countries.add_child(country_search)
	country_list = OptionButton.new()
	country_list.name = "AllNations"
	country_list.fit_to_longest_item = false
	country_list.clip_text = true
	country_list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	country_list.get_popup().max_size.y = 420
	countries.add_child(country_list)
	country_search.text_changed.connect(_filter_countries)
	country_search.text_submitted.connect(func(_query: String):
		if country_list.item_count == 1: select_nation(str(country_list.get_item_metadata(0))))
	country_list.item_selected.connect(func(index: int): select_nation(str(country_list.get_item_metadata(index))))
	caption = host._label(self, "Click inhabited land or choose any playable nation from the list.")
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	play = host._button(self, "Play selected nation", func():
		if selected in country_tags: nation_chosen.emit(selected))
	play.disabled = true
	play.custom_minimum_size.y = 40
	play.add_theme_font_size_override("font_size", 20)
	play.add_theme_stylebox_override("normal", host._style("#174c45", "#c99b52", 7))
	play.add_theme_stylebox_override("hover", host._style("#236457", "#f7de99", 7))
	play.add_theme_color_override("font_color", Color("#fff0c9"))
	play.add_theme_color_override("font_hover_color", Color.WHITE)
	_filter_countries("")
	_mode("political")
	if host.country_menu.selected >= 0: select_nation(str(host.country_menu.get_item_metadata(host.country_menu.selected).tag))

func _resize_atlas() -> void:
	var size_available := get_tree().root.get_visible_rect().size
	map.custom_minimum_size = Vector2(clampf(size_available.x * .79, 780., 1460.),
		clampf(size_available.y * .54, 300., 760.)).floor()

func _add_region(title: String,bounds: Array) -> void:
	var start := Vector2(bounds[0],bounds[1])
	if not _atlas_bounds().intersects(Rect2(start,Vector2(bounds[2],bounds[3])-start)): return
	region_selector.add_item(title)
	region_selector.set_item_metadata(region_selector.item_count-1,bounds)
func _region_selected(index: int) -> void:
	var bounds: Array=region_selector.get_item_metadata(index)
	if bounds.is_empty():
		zoom=1.;center=Vector2(.5,.5);map.queue_redraw()
	else:_focus_region(bounds)

func _filter_countries(query: String) -> void:
	country_list.clear()
	var needle := query.strip_edges().to_lower()
	for tag: String in country_tags:
		var title := "%s — %s" % [catalog.countries[tag].get("name", tag), tag]
		var country: Dictionary = catalog.countries[tag]
		var seat: Dictionary = catalog.provinces.get(country.get("capital",""),{})
		var aliases := {"VDAI":"Dai Viet Tay Do Thang Long","PSUG":"Cebu","XNYU":"Mongolia Mongols","XOIR":"Oirats Mongolia","XSAK":"Yakutia Yakut","XCHK":"Chukotka","XBAI":"Lake Baikal"}
		var terms := "%s %s %s %s %s %s %s" % [title,country.get("short_name",""),country.get("capital_name",""),seat.get("name",""),country.get("primary_culture",""),seat.get("region",""),aliases.get(tag,"")]
		if country.get("region_pack","")=="southern":
			var region_name := str(seat.get("region",""))
			title = str(country.name) + (" — " + region_name if not region_name.is_empty() and region_name != country.name else "")
			if country.get("primary_culture","")=="Māori": terms+=" New Zealand Maori"
			terms += " "+str(country.get("continent",""))+" "+str(country.get("southern_style",""))
			terms += " "+str({"SMEL":"Malacca Malaysia","SKED":"Kedah Malaysia","SHWA":"Hawaii",
				"SEOR":"Sydney","SNOO":"Perth","SARR":"Alice Springs","STAM":"Auckland New Zealand"}.get(tag,""))
		if not needle.is_empty() and not terms.to_lower().contains(needle): continue
		country_list.add_item(title)
		country_list.set_item_metadata(country_list.item_count - 1, tag)
		var realm:Dictionary=catalog.countries[tag]
		country_list.set_item_tooltip(country_list.item_count-1,str(realm.get("name",tag))+"\nRuler: "+str(realm.get("starting_ruler",""))+"\n"+preload("res://ui/nation_content.gd").tooltip(catalog,realm))
		if tag == selected: country_list.select(country_list.item_count - 1)
	country_list.disabled = country_list.item_count == 0
	if country_list.item_count == 0: country_list.text = "No matching countries"
	elif selected.is_empty() or country_list.get_item_metadata(country_list.selected) != selected:
		country_list.select(-1)
		country_list.text = "Choose a nation (%d)" % country_list.item_count

func select_nation(tag: String, location := Vector2(-1, -1), focus := true) -> bool:
	if tag not in country_tags: return false
	selected = tag
	point = location
	if point.x < 0:
		var stored: Array = preview.get("country_points", {}).get(tag, [])
		if stored.size() == 2: point = Vector2(float(stored[0]), float(stored[1]))
		else:
			var capital := str(catalog.countries[tag].get("capital", ""))
			var province: Dictionary = catalog.provinces.get(capital, {})
			if province.get("owner", "") != tag or not province.get("habitable", false) or province.get("impassable", false):
				province = {}
				for candidate: Dictionary in catalog.provinces.values():
					if candidate.get("owner", "") == tag and candidate.get("habitable", false) and not candidate.get("impassable", false): province = candidate; break
			if not province.is_empty(): point = _province_uv(province)
	if focus and point.x >= 0:
		# Selecting from the country list should also find tiny island groups.
		if catalog.has("southern_expansion_version") and location.x < 0 and is_node_ready():
			zoom = maxf(zoom,minf(8.,maximum_zoom))
		center = point
		_clamp_center()
	caption.text = "%s (%s)" % [catalog.countries[tag].get("name", tag), tag]
	_show_tradition(tag)
	caption.text += "\n" + preload("res://ui/nation_content.gd").marker(catalog,catalog.countries[tag])
	caption.tooltip_text = preload("res://ui/nation_content.gd").tooltip(catalog,catalog.countries[tag])
	play.text = "Play as " + str(catalog.countries[tag].get("short_name", tag))
	play.disabled = false
	var listed := false
	for index in country_list.item_count:
		if country_list.get_item_metadata(index) == tag:
			country_list.select(index)
			listed = true
			break
	# Clicking land outside the filtered results must not leave the old realm
	# apparently selected in the dropdown.
	if not listed:
		country_search.clear()
		_filter_countries("")
	map.queue_redraw()
	return true

func _show_tradition(tag:String) -> void:
	if catalog.countries[tag].get("region_pack","") in ["frontier","southern"]:
		var local: Dictionary = catalog.countries[tag]
		var details := PackedStringArray([str(local.name)])
		for label: String in [local.capital_name,local.primary_culture,local.primary_religion]:
			if not label.is_empty() and not details.has(label): details.append(label)
		caption.text = "   ·   ".join(details)
	elif household_traditions.has(tag):
		var info: Dictionary=household_traditions[tag]
		caption.text+="   ·   "+str(info.origin)+"   ·   "+str(info.benefit)

func _mode(value: String) -> void:
	if value not in MODES: return
	for key: String in _mode_buttons:
		var tab: Button = _mode_buttons[key]
		tab.set_pressed_no_signal(key == value)
		if key == value:
			tab.add_theme_stylebox_override("pressed", EconomyStyle.make_theme().get_stylebox("normal", "EconomyGoldButton"))
			tab.add_theme_color_override("font_pressed_color", Color("#261a09"))
		else:
			tab.remove_theme_stylebox_override("pressed")
			tab.remove_theme_color_override("font_pressed_color")
	if mode == value and texture != null: return
	mode = value
	texture = null
	if not preview.is_empty():
		# Read current source PNGs, not an older imported cache after rebaking.
		var image := Image.load_from_file(ProjectSettings.globalize_path(prefix + mode + ".png"))
		if image != null and not image.is_empty():
			if atlas_labels: image.generate_mipmaps()
			texture = ImageTexture.create_from_image(image)
	if is_instance_valid(preview_notice): preview_notice.visible = texture == null or picks == null
	for control in _zoom_controls: control.disabled = texture == null
	region_selector.disabled = texture == null
	if is_instance_valid(map): map.queue_redraw()

func _focus_region(bounds: Array) -> void:
	if texture == null: return
	var frame := _atlas_bounds()
	var start := Vector2(bounds[0],bounds[1])
	var region := Rect2(start, Vector2(bounds[2],bounds[3])-start).intersection(frame)
	if not region.has_area(): return
	var minimum := (region.position-frame.position) / frame.size
	var span := region.size / frame.size
	center = minimum + .5 * span
	var pixels := (_extent() / zoom * span).max(Vector2.ONE)
	zoom = clampf(.88 * minf(map.size.x/pixels.x,map.size.y/pixels.y),1.,maximum_zoom)
	if catalog.countries.has("JMNG") and float(bounds[0]) < -3000.:
		# Keep both Liaodong and the southern tip of Hainan in frame.
		zoom = clampf(.95 * minf(map.size.x/pixels.x,map.size.y/pixels.y),1.,maximum_zoom)
	_clamp_center()
	map.queue_redraw()

func _extent() -> Vector2:
	if texture == null or not is_instance_valid(map): return Vector2.ZERO
	return texture.get_size() * minf(map.size.x / texture.get_width(), map.size.y / texture.get_height()) * zoom

func _clamp_center() -> void:
	var extent := _extent()
	if extent.x <= 0 or extent.y <= 0: return
	for axis in 2:
		var margin := minf(0.5, map.size[axis] / (2 * extent[axis]))
		center[axis] = clampf(center[axis], margin, 1 - margin)

func map_rect() -> Rect2:
	var extent := _extent()
	if extent.x <= 0 or extent.y <= 0: return Rect2()
	_clamp_center()
	return Rect2(map.size / 2 - center * extent, extent)

func zoom_at(position: Vector2, factor: float) -> void:
	var before := map_rect()
	if not before.has_area(): return
	var uv := (position - before.position) / before.size
	zoom = clampf(zoom * factor, 1.0, maximum_zoom)
	center = uv - (position - map.size / 2) / _extent()
	_clamp_center()
	map.queue_redraw()

func _draw_map() -> void:
	_zoom_display.text = "%.0f%%" % (zoom * 100.) if texture != null else "—"
	map.draw_rect(Rect2(Vector2.ZERO, map.size), Color("#193443"))
	if texture != null: map.draw_texture_rect(texture, map_rect(), false)
	if atlas_labels and zoom >= PROVINCE_ZOOM:
		if not _border_image_read:
			_border_image_read = true
			var path := prefix + "province_borders.png"
			if FileAccess.file_exists(path):
				var lines := Image.load_from_file(ProjectSettings.globalize_path(path))
				if lines != null and not lines.is_empty():
					lines.generate_mipmaps()
					province_borders = ImageTexture.create_from_image(lines)
		if province_borders != null: map.draw_texture_rect(province_borders, map_rect(), false)
	if point.x >= 0 and texture != null:
		var position := map_rect().position + point * map_rect().size
		map.draw_circle(position, 9, Color("#111c23"), true, -1.0, true)
		map.draw_circle(position, 5, Color("#ffcd59"), true, -1.0, true)
		map.draw_arc(position, 8, 0, TAU, 32, Color.WHITE, 1.5, true)
	if atlas_labels and texture != null:
		_layout_labels()
		atlas_labels.draw(map, selected)
	map.draw_rect(Rect2(Vector2.ZERO, map.size).grow(-1), Color("#bd9a5c"), false, 2.)

func _layout_labels() -> void:
	_label_map_rect = map_rect()
	atlas_labels.layout(_label_map_rect, map.size, preview, catalog, zoom >= PROVINCE_ZOOM, _owner_at, _province_id_at)

func _province_id_at(position: Vector2) -> String:
	return str(_province_at(position, _label_map_rect).get("province", ""))

func _owner_at(position: Vector2) -> String:
	var row := _province_at(position, _label_map_rect)
	return str(row.get("owner", ""))

func _province_at(position: Vector2, rect: Rect2) -> Dictionary:
	if picks == null or not rect.has_area() or not Rect2(Vector2.ZERO, map.size).has_point(position) or not rect.has_point(position): return {}
	var uv := (position - rect.position) / rect.size
	var pixel := picks.get_pixel(clampi(int(uv.x * picks.get_width()), 0, picks.get_width() - 1), clampi(int(uv.y * picks.get_height()), 0, picks.get_height() - 1))
	var index := pixel.r8 + pixel.g8 * 256 + pixel.b8 * 65536
	if index <= 0 or index >= preview.locations.size() or preview.locations[index] == null: return {}
	return preview.locations[index]

func choose_at(position: Vector2) -> String:
	if atlas_labels:
		_layout_labels()
		var label_tag: String = atlas_labels.tag_at(position)
		if not label_tag.is_empty() and select_nation(label_tag, Vector2(-1, -1), false): return label_tag
	var rect := map_rect()
	var row := _province_at(position, rect)
	if row.is_empty(): return ""
	var uv := (position - rect.position) / rect.size
	var province: Dictionary = catalog.provinces.get(str(row.province), {})
	if not province.get("habitable", false) or province.get("impassable", false): return ""
	var tag := str(province.get("owner", "Neutral"))
	if not select_nation(tag, uv, false): return ""
	caption.text = "%s — %s (%s)" % [catalog.countries[tag].get("name", tag), province.get("name", row.province), tag]
	_show_tradition(tag)
	return tag

func _pick(event: InputEvent) -> void:
	if event is InputEventMouseButton:
		if event.pressed and event.button_index in [MOUSE_BUTTON_WHEEL_UP, MOUSE_BUTTON_WHEEL_DOWN]:
			zoom_at(event.position, 1.2 if event.button_index == MOUSE_BUTTON_WHEEL_UP else 1.0 / 1.2)
		elif event.button_index in [MOUSE_BUTTON_LEFT, MOUSE_BUTTON_RIGHT, MOUSE_BUTTON_MIDDLE]:
			if event.pressed:
				if _drag_button != 0: return
				_drag_button = event.button_index; _dragging = true; _moved = 0
			elif event.button_index == _drag_button:
				_drag_button = 0; _dragging = false
				if _moved < 5 and event.button_index == MOUSE_BUTTON_LEFT: choose_at(event.position)
		map.accept_event()
	elif event is InputEventMouseMotion and _dragging:
		if (event.button_mask & (1 << (_drag_button - 1))) == 0:
			_drag_button = 0; _dragging = false; return
		var rect := map_rect()
		if not rect.has_area(): return
		_moved += event.relative.length()
		center -= event.relative / rect.size
		_clamp_center()
		map.queue_redraw(); map.accept_event()
