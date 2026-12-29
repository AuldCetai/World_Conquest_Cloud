extends Control
const MapData = preload("res://map/map_data.gd")
const Locale = preload("res://ui/localization.gd")
const LoadBudget = preload("res://map/map_load_budget.gd")
const StaticLabels = preload("res://map/static_location_labels.gd")
const MARKER_SHADER = preload("res://map/marker_sprite.gdshader")
const Landmarks = preload("res://map/japan_landmarks.gd")
const Detail = preload("res://map/japan_closeup.gd")
const ATLAS_MODES := ["Political", "Provinces", "Terrain"]
## Screen-space retained overlay layer: original PNG sprites/flags, original
## plaque arrangement, province/country text, and explicit simulation routes.

var selection_box := Rect2()
var map_view: Control
var data: MapData
var armies: Array = []
var player_tag := ""
var show_country_names := false
var show_locations := true
var show_capitals := true
var show_armies := true
var borders_only := false
var font: Font
var sprite_cache: Dictionary = {}
var country_centers: Dictionary = {}
var label_mode := "Political"
var static_labels = StaticLabels.new()
var _static_label_budget: LoadBudget
var _label_language := ""
var country_label_builds := 0
var country_layout_jobs := 0
var _country_cache: Dictionary = {}
var _previous_owners: Dictionary = {}
var _pending_owners := {}
var country_layout = preload("res://map/country_label_layout.gd").new()
var tactical_records: Array = []
var goods_records: Array = []
const GOODS_CELL := 96.
var _good_cells := {}
var market_records: Array = []
var goods_textures: Dictionary = {}
var _label_rings: Dictionary = {}
var country_label_layout_us := 0
var label_outline_bytes := 0
var battle_hit_boxes: Array = []
var army_hit_boxes: Array = []
var army_markers = preload("res://map/army_map_markers.gd").new()
var recruitment = preload("res://map/japan_recruitment.gd").new()
var construction = preload("res://map/japan_construction.gd").new()
var marches = preload("res://map/japan_march_routes.gd").new()
var location_batch: MeshInstance2D
var capital_emblems: Node2D
var capital_batch: MeshInstance2D
var settlement_development: Dictionary = {}
var settlement_layout_seed := 0
var settlement_atlas: Texture2D
var settlement_sites: Dictionary = {}
var compact_towns := {}
var _island_towns := {}
const NAME_MODES := ["Political", "Ownership (polygons)", "Connections"]
const NAME_FADE_START := 5.5
const NAME_FADE_END := 7.5

func configure(view: Control, value: MapData, budget: LoadBudget = null) -> void:
	map_view = view
	data = value
	if capital_emblems == null:
		capital_emblems = preload("res://map/capital_layer.gd").new()
		capital_emblems.name = "CapitalMarkers"
		add_child(capital_emblems)
	capital_emblems.configure(view, value)
	_label_language = Locale.language
	settlement_development = {}
	settlement_layout_seed = 0
	recruitment.clear()
	construction.clear()
	marches.configure(data)
	set_process(false)
	settlement_atlas = data.load_texture("res://Assets/graphics_lab/settlements_topdown.png") if data.scenario.get("id") == "japan_1400" else null
	settlement_sites = data._read_json("res://data/scenarios/japan_1400/settlement_sites.json") if settlement_atlas != null else {}
	_island_towns = {}
	compact_towns = {}
	if settlement_atlas != null:
		for region: Dictionary in data.modules:
			if region.id != "ryukyu": continue
			_island_towns = region.get("towns", {})
			for pid: String in _island_towns:
				settlement_sites[pid] = _island_towns[pid].site
	_reset_static_labels()
	_country_cache.clear()
	_previous_owners.clear()
	_label_rings.clear()
	label_outline_bytes = 0
	# The original overlay sprite builder uses the Windows Arial system font.
	var system_font := SystemFont.new()
	system_font.font_names = PackedStringArray(["Arial"])
	if data.scenario.get("id","")=="japan_1400":
		system_font.subpixel_positioning=TextServer.SUBPIXEL_POSITIONING_ONE_QUARTER
		system_font.hinting=TextServer.HINTING_LIGHT
	font = system_font
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	var font_path := str(data.scenario.get("font_path", ""))
	if not font_path.is_empty() and ResourceLoader.exists(font_path):
		font = load(font_path) as Font
	for kind: String in ["location", "capital", "fort", "battle", "siege"]:
		var path := "res://Assets/graphics_lab/" + kind + ".png"
		var texture := data.load_texture(path)
		if texture != null:
			sprite_cache[kind] = texture
	country_layout.index_lakes(data)
	build_economic_markers()
	await rebuild_country_centers(budget)
	if budget != null and budget.cancelled:
		return
	rebuild_markers()
	_request_static_labels()
	queue_redraw()

func _reset_static_labels() -> void:
	if _static_label_budget != null:
		_static_label_budget.cancelled = true
		_static_label_budget = null
	static_labels = StaticLabels.new()

func invalidate_static_labels() -> void:
	_reset_static_labels()
	_request_static_labels()

func refresh_label_language() -> void:
	if _label_language==Locale.language:return
	_label_language=Locale.language
	if data==null or font==null:return
	invalidate_static_labels()
	# Only a language change refreshes text metrics. Normal mode/camera changes
	# retain the existing records; unchanged country names still use their cache.
	rebuild_country_centers.call_deferred()
	queue_redraw()

func set_label_mode(mode: String) -> void:
	var refresh_towns := settlement_atlas != null and label_mode != mode
	label_mode = mode
	# Changing the map mode need not move the camera.
	if refresh_towns:
		update_camera()
	else:
		_request_static_labels()
	queue_redraw()

func _request_static_labels() -> void:
	if borders_only: return
	if data == null or map_view == null or static_labels.builds != 0 or _static_label_budget != null:
		return
	var automatic: bool = show_country_names and label_mode in NAME_MODES and map_view.zoom > NAME_FADE_START
	if label_mode not in ["Provinces", "Areas"] and not automatic:
		return
	_static_label_budget = LoadBudget.new()
	# This job starts on first zoom while the user is already playing.
	_static_label_budget.slice_usec = 1600
	_build_static_labels.call_deferred(static_labels, _static_label_budget)

func _build_static_labels(labels, budget: LoadBudget) -> void:
	if budget.cancelled:
		return
	await labels.build(self, budget)
	if budget.cancelled:
		return
	_static_label_budget = null
	queue_redraw()

func affects_capitals(ids: PackedStringArray) -> bool:
	for country: Dictionary in data.countries.values():
		if str(country.get("capital", country.get("capital_province", ""))) in ids:
			return true
	return false

func rebuild_markers() -> void:
	capital_emblems.rebuild()
	# All settlements share one roof atlas and at most two mesh draws.
	for item: MeshInstance2D in [location_batch, capital_batch]:
		if is_instance_valid(item):
			remove_child(item)
			item.queue_free()
	location_batch = null
	capital_batch = null
	var japanese := settlement_atlas != null
	var seats := {}
	for tag: String in data.countries:
		var country: Dictionary = data.countries[tag]
		var id := str(country.get("capital", country.get("capital_province", "")))
		if data.centers.has(id) and (not japanese or data.owner(id) == tag):
			seats[id] = true
	var towns := PackedStringArray()
	var capitals := PackedStringArray()
	for id: String in data.province_ids:
		if data.provinces[id].get("region_pack","") in ["korea","ming","frontier","southern"]: continue
		if int(data.visibility.get(id, 2)) < 2 or data.is_water(id):
			continue
		if seats.has(id):
			capitals.append(id)
		if not japanese or (not seats.has(id) and data.provinces[id].get("habitable", true)):
			towns.append(id)
	location_batch = _marker_batch("Locations", towns, false)
	capital_batch = _marker_batch("Capitals", capitals, true)
	update_camera()

func settlement_variant(id: String) -> int:
	return hash([id, settlement_layout_seed]) & 31

func settlement_site(id: String) -> Array:
	var center: Vector2 = data.centers[id]
	var site: Array = settlement_sites.get(id, [])
	if site.size() == 5 and center.is_equal_approx(Vector2(site[0], site[1])):
		return site
	# A map editor can move a town away from its baked site. Bound the new
	# footprint to the actual polygon, then reuse it for later snapshots.
	var clearance := 0.0
	for ring: PackedVector2Array in data.outlines.get(id, []):
		if not Geometry2D.is_point_in_polygon(center, ring):
			continue
		clearance = INF
		for i in ring.size():
			var nearest := Geometry2D.get_closest_point_to_segment(center, ring[i - 1], ring[i])
			clearance = minf(clearance, center.distance_to(nearest))
		break
	site = [center.x, center.y, center.x, center.y, clearance]
	settlement_sites[id] = site
	return site

func _marker_batch(label: String, ids: PackedStringArray, is_capital: bool) -> MeshInstance2D:
	if ids.is_empty():
		return null
	var vertices := PackedVector2Array()
	var uvs := PackedVector2Array()
	var colors := PackedColorArray()
	var indices := PackedInt32Array()
	vertices.resize(ids.size() * 4)
	uvs.resize(ids.size() * 4)
	colors.resize(ids.size() * 4)
	indices.resize(ids.size() * 6)
	var japanese := settlement_atlas != null
	for index in range(ids.size()):
		var id := ids[index]
		var encoded := Vector2.ZERO
		var tint := Color.WHITE
		var point: Vector2 = data.centers[id]
		if japanese:
			var site := settlement_site(id)
			point = Vector2(site[2], site[3])
			# Encode a conservative land clearance in eighths of a map unit.
			tint.r = clampf(floorf(float(site[4]) * 8.0), 0.0, 255.0) / 255.0
			if compact_towns.has(id): tint.r = floorf(float(site[4])*2.)/255.
			if _island_towns.has(id): tint.g = 0.0
			elif Landmarks.SITES.has(id):
				tint.b = float(Landmarks.SITES[id]) / 255.
				tint.g = float(Landmarks.WIDTH[id]) * 8. / 255.
			var level: int
			if settlement_development.has(id):
				level = int(settlement_development[id])
			else:
				var dev: Dictionary = data.provinces[id].get("development", {})
				level = int(dev.get("Agriculture", 0)) + int(dev.get("Commerce", 0)) + int(dev.get("Infrastructure", 0))
			# Four house layouts, each with eight orientations. The same province
			# retains both as it grows and when a campaign is loaded again.
			encoded = Vector2(2 * maxi(level, 0), 2 * settlement_variant(id))
		else:
			tint = Color(1.0, 0.83, 0.3) if is_capital else data.country_color(data.owner(id))
		var vertex := index * 4
		# Fixed quad topology. Avoid temporary arrays inside the index loop.
		for corner in 4:
			vertices[vertex + corner] = point
			colors[vertex + corner] = tint
		uvs[vertex] = encoded
		uvs[vertex+1] = encoded + Vector2.RIGHT
		uvs[vertex+2] = encoded + Vector2.DOWN
		uvs[vertex+3] = encoded + Vector2.ONE
		var triangle := index * 6
		indices[triangle] = vertex
		indices[triangle+1] = vertex+1
		indices[triangle+2] = vertex+2
		indices[triangle+3] = vertex+2
		indices[triangle+4] = vertex+1
		indices[triangle+5] = vertex+3
	var arrays: Array = []
	arrays.resize(Mesh.ARRAY_MAX)
	arrays[Mesh.ARRAY_VERTEX] = vertices
	arrays[Mesh.ARRAY_TEX_UV] = uvs
	arrays[Mesh.ARRAY_COLOR] = colors
	arrays[Mesh.ARRAY_INDEX] = indices
	var mesh := ArrayMesh.new()
	mesh.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES, arrays, [], {}, Mesh.ARRAY_FLAG_USE_2D_VERTICES)
	# The shader moves world-coordinate vertices into screen space. Its AABB
	# must cover the viewport as well as the original map-coordinate extent.
	mesh.custom_aabb = AABB(Vector3(-1000000, -1000000, -1), Vector3(2000000, 2000000, 2))
	var material := ShaderMaterial.new()
	material.shader = MARKER_SHADER
	material.set_shader_parameter("capital", is_capital)
	material.set_shader_parameter("illustrated", japanese)
	if japanese: material.set_shader_parameter("compounds",Landmarks.texture())
	var item := MeshInstance2D.new()
	item.name = label
	item.mesh = mesh
	item.texture = settlement_atlas if japanese else sprite_cache.get("capital" if is_capital else "location")
	if japanese:
		item.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	item.material = material
	item.show_behind_parent = true
	add_child(item)
	return item

func update_camera() -> void:
	_request_static_labels()
	if capital_emblems != null:
		capital_emblems.visible = show_capitals
		capital_emblems.queue_redraw()
	var regional := settlement_atlas != null and Detail.enabled and label_mode in ATLAS_MODES
	for item: MeshInstance2D in [location_batch, capital_batch]:
		if is_instance_valid(item):
			var material := item.material as ShaderMaterial
			material.set_shader_parameter("map_zoom", map_view.zoom)
			material.set_shader_parameter("map_offset", map_view.offset)
			if settlement_atlas != null:
				material.set_shader_parameter("regional", regional)
	if is_instance_valid(location_batch):
		location_batch.visible = show_locations
	if is_instance_valid(capital_batch):
		capital_batch.visible = show_capitals

func update_country_owners(transfers: PackedStringArray) -> void:
	# Ownership, colours, borders and picking are already live. At province
	# zoom the curved country names are invisible, even over land. Collapse
	# repeated transfers into one layout when the names become visible.
	for id: String in transfers: _pending_owners[id] = true
	if not borders_only and name_opacities().x > .001: _flush_country_names()

func _flush_country_names() -> void:
	if not _pending_owners.is_empty():
		rebuild_country_centers(null, PackedStringArray(_pending_owners.keys()))

func rebuild_country_centers(budget: LoadBudget = null, transfers := PackedStringArray()) -> void:
	_pending_owners.clear()
	var layout_started := Time.get_ticks_usec()
	var paused_at_start := budget.paused_usec if budget != null else 0
	country_label_builds += 1
	var partial := not transfers.is_empty() and not _previous_owners.is_empty()
	var prior_owners := _previous_owners
	if not partial:
		country_centers.clear()
		_previous_owners = {}
	country_layout.font = font
	country_layout.geometry = _label_rings
	country_layout.bounds = data.bounds
	var holdings: Dictionary = {}
	var dirty: Dictionary = {}
	# The owner index is populated in province order. A transfer changes
	# membership of the losing and gaining realms only, preserving that order.
	for id: String in transfers if partial else data.province_ids:
		if data.is_water(id): continue
		var tag := data.owner(id)
		var previous := str(prior_owners.get(id, "Unknown"))
		if previous != tag and (partial or (previous not in ["Unknown", ""] and tag not in ["Unknown", ""])):
			dirty[previous] = true
			dirty[tag] = true
		_previous_owners[id] = tag
	for id: String in _previous_owners:
		var tag: String = _previous_owners[id]
		if partial and not dirty.has(tag): continue
		if tag.to_lower() in ["neutral", "unknown", ""] or int(data.visibility.get(id, 2)) == 0: continue
		if not holdings.has(tag): holdings[tag] = []
		holdings[tag].append(id)
	for tag: String in dirty.keys() if partial else _country_cache.keys():
		if not holdings.has(tag):
			_country_cache.erase(tag)
			country_centers.erase(tag)
	for tag: String in holdings:
		if budget != null:
			await budget.yield_if_needed(get_tree())
			if budget.cancelled:
				return
		var ids: Array = holdings[tag]
		var text := Locale.text(str(data.countries.get(tag, {}).get("short_name", data.countries.get(tag, {}).get("name", tag))))
		var cached: Dictionary = _country_cache.get(tag, {})
		# Discovery may enlarge support, but only a real ownership transfer may
		# move an already drawn name. Camera, control and fog never lay it out.
		var cached_ids: Array = cached.get("ids", [])
		if not dirty.has(tag) and cached.get("text") == text and (cached_ids == ids or cached_ids.all(func(id): return id in ids)):
			cached.ids = ids.duplicate()
			country_centers[tag] = cached.records
			continue
		for id: String in ids: _label_geometry(id)
		var remaining: Dictionary = {}
		for id: String in ids: remaining[id] = true
		var components: Array = []
		for start: String in ids:
			if not remaining.erase(start): continue
			var component: Array = [start]
			var index := 0
			var area := 0.0
			while index < component.size():
				for ring: PackedVector2Array in _label_geometry(component[index]): area += country_layout.area(ring)
				for neighbour: String in data.provinces[component[index]].get("neighbors", []):
					if remaining.has(neighbour): remaining.erase(neighbour); component.append(neighbour)
				index += 1
			components.append({"ids": component, "area": area})
		components.sort_custom(func(a, b): return a.area > b.area)
		var records: Array = []
		for component: Dictionary in components.slice(0, 2):
			if component.area < 4 or component.area < components[0].area * .2: continue
			country_layout_jobs += 1
			var command: bool = data.countries.get(tag,{}).get("region_pack","") in ["ming","korea","frontier","southern"] or data.provinces.get(str(data.countries.get(tag,{}).get("capital","")),{}).get("region_pack","") in ["ming","korea","frontier","southern"]
			var record: Dictionary = country_layout.layout(text, component.ids,76. if command else 8.)
			if not record.is_empty() and command: record["regional"] = true
			if record.is_empty(): continue
			if records.any(func(other): return other.bounds.intersects(record.bounds)): continue
			# Visibility is checked per glyph below; anchor ID is used by tools only.
			record["anchor"] = component.ids[0]
			record["owner"] = tag
			record["ids"] = component.ids
			# Cache glyph visibility support once; panning never repeats polygon
			# queries. Suppress the whole glyph if any part crosses unknown land.
			for glyph: Dictionary in record.glyphs:
				var box := Rect2(glyph.quad[0], Vector2.ZERO)
				for point: Vector2 in glyph.quad: box = box.expand(point)
				var support: Array = []
				for id: String in component.ids:
					if not box.intersects(data.bounds[id], true): continue
					for ring: PackedVector2Array in _label_geometry(id):
						var intersects := false
						for piece: PackedVector2Array in Geometry2D.intersect_polygons(glyph.quad, ring):
							if country_layout.area(piece) > .00001: intersects = true; break
						if intersects: support.append(id); break
				glyph["support"] = support
			records.append(record)
		country_centers[tag] = records
		_country_cache[tag] = {"ids": ids.duplicate(), "text": text, "records": records}
	country_label_layout_us = Time.get_ticks_usec() - layout_started
	if budget != null:
		country_label_layout_us -= budget.paused_usec - paused_at_start

func _label_geometry(id: String) -> Array:
	if not _label_rings.has(id):
		var rings: Array = data.outlines.get(id, []).duplicate()
		if rings.is_empty():
			for precise: PackedFloat64Array in data.precise_outlines.get(id, []):
				var ring := PackedVector2Array()
				ring.resize(precise.size() / 2)
				for index in range(ring.size()): ring[index] = Vector2(precise[index * 2], precise[index * 2 + 1])
				rings.append(ring)
		_label_rings[id] = rings
		for ring: PackedVector2Array in rings: label_outline_bytes += ring.size() * 8
	return _label_rings[id]

func _draw_cached_label(record: Dictionary, opacity := 1.0) -> void:
	if opacity <= .001: return
	if map_view.zoom < float(record.minimum_zoom): return
	var point: Vector2 = map_view.world_to_screen(record.position)
	var zoom: float = map_view.zoom
	var regional: bool = record.get("regional",false)
	if data.scenario.get("id","") == "japan_1400":
		# Clip the complete name, not individual glyphs. Assess cached ink
		# bounds in screen space without rebuilding any geographic layout.
		var rect := Rect2(map_view.world_to_screen(record.bounds.position), record.bounds.size * zoom)
		var clip := rect.intersection(Rect2(Vector2.ZERO, size))
		if not clip.has_area(): return
		opacity *= smoothstep(0.55, 0.96, clip.get_area() / maxf(rect.get_area(), 0.01))
		var pixels := float(record.font_scale) * 48.0 * zoom
		opacity *= smoothstep(7.0, 10.0, pixels)
		# Very large territorial labels fade out before a single letter can
		# cover an entire settlement, retaining the relative country sizes.
		if regional: opacity *= 1.0 - smoothstep(68.0, 126.0, pixels)
		if opacity < 0.01: return
	if regional:
		# The layout already fits actual holdings. Do not flatten large nations
		# to a fixed screen font size; retain their territorial scale.
		opacity *= 1. - smoothstep(2.2,4.2,map_view.zoom)
		if opacity < .01: return
		for glyph: Dictionary in record.glyphs:
			if glyph.support.is_empty() or glyph.support.any(func(id): return int(data.visibility.get(id, 0)) == 0): return
	var scale_factor: float = zoom * float(record.font_scale)
	var outline := Color("#16232d"); outline.a = opacity
	var ink := Color.WHITE; ink.a = opacity
	for glyph: Dictionary in record.glyphs:
		var screen: Vector2 = point + glyph.offset * zoom
		if not _on_screen(screen, 100): continue
		if not regional and (glyph.support.is_empty() or glyph.support.any(func(id): return int(data.visibility.get(id, 0)) == 0)): continue
		draw_set_transform(screen, glyph.angle, Vector2.ONE * scale_factor)
		draw_string_outline(font, glyph.baseline, glyph.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 48, 3, outline)
		draw_string(font, glyph.baseline, glyph.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 48, ink)
	draw_set_transform(Vector2.ZERO)

func _point(id: String) -> Vector2:
	return map_view.world_to_screen(data.centers.get(id, Vector2.ZERO))

func marker_bounds() -> Rect2:
	var viewport := Rect2(Vector2.ZERO, size)
	if data.scenario.get("id", "") != "japan_1400": return viewport
	var chart := Rect2(map_view.world_to_screen(data.world_rect.position), data.world_rect.size * map_view.zoom)
	return viewport.intersection(chart)

func battle_card(point: Vector2) -> Rect2:
	var rect := Rect2(point + Vector2(-42, -53), Vector2(84, 26))
	var bounds := marker_bounds().grow(-4)
	if bounds.has_point(point):
		rect.position = rect.position.clamp(bounds.position, (bounds.end - rect.size).max(bounds.position))
	return rect

func build_economic_markers() -> void:
	goods_records.clear()
	_good_cells.clear()
	market_records.clear()
	for id: String in data.province_ids:
		if data.is_water(id): continue
		var good := str(data.provinces[id].get("resource", "none"))
		if not goods_textures.has(good): goods_textures[good] = data.load_texture("res://Assets/ui/goods/" + good + ".png")
		if goods_textures[good] == null or not data.centers.has(id): continue
		var point: Vector2 = data.centers[id]
		var cell := Vector2i((point / GOODS_CELL).floor())
		if not _good_cells.has(cell): _good_cells[cell] = []
		_good_cells[cell].append(goods_records.size())
		goods_records.append({"province": id, "good": good, "point": point})
	for hub: String in data.scenario.get("market_centres", {}):
		var entry: Variant = data.scenario.market_centres[hub]
		var id := str(entry.get("province", entry.get("centre", ""))) if entry is Dictionary else str(entry)
		if data.centers.has(id): market_records.append({"province": id, "market": hub})

# Group by icon anchor, not by province bounds. Each marker occurs once.
# Sort the local indices to preserve paint order for overlapping islands.
func _visible_goods() -> Array:
	var area := Rect2(Vector2.ZERO, size).grow(25.)
	var lo := Vector2i((map_view.screen_to_world(area.position) / GOODS_CELL).floor())
	var hi := Vector2i((map_view.screen_to_world(area.end) / GOODS_CELL).floor())
	if (hi.x-lo.x+1)*(hi.y-lo.y+1) >= _good_cells.size(): return goods_records
	var indices := []
	for x in range(lo.x, hi.x+1):
		for y in range(lo.y, hi.y+1):
			var cell := Vector2i(x,y)
			if _good_cells.has(cell): indices.append_array(_good_cells[cell])
	indices.sort()
	var result := []
	for i: int in indices: result.append(goods_records[i])
	return result

func _draw_tactical() -> void:
	battle_hit_boxes.clear()
	for record: Dictionary in tactical_records:
		# Expected encounters are rendered once from observer-filtered travel.
		# The old small contact sprite would otherwise duplicate the new swords.
		if str(record.get("kind", "")) == "contact": continue
		var id := str(record.get("province", ""))
		if record.kind == "fort" and data.countries.has("JMNG"):
			# Hide tactical pins at atlas scale, and use the actual fort at close range.
			if map_view.zoom < 1.15 or (map_view.zoom >= 3.0 and map_view.show_locations): continue
		if not data.centers.has(id) or int(data.visibility.get(id, 0)) < 2: continue
		var point := _point(id)
		var offset: Vector2 = {"fort": Vector2(-14, -12), "battle": Vector2(0, -20), "siege": Vector2(14, -12)}.get(record.kind, Vector2.ZERO)
		if not _on_screen(point): continue
		if record.kind == "battle":
			battle_hit_boxes.append({"rect":battle_card(point),"province":id,
				"flags":record.get("flags",[]),"resolved":record.get("resolved",false)})
		else:
			_sprite(str(record.kind), point + offset, 16.0, Color.WHITE)
	if data.scenario.get("id","") == "japan_1400" and label_mode in ["Trade goods","Markets"]:
		_draw_regional_economy()
		return
	if label_mode == "Trade goods":
		for record: Dictionary in _visible_goods():
			if int(data.visibility.get(record.province, 0)) < 1: continue
			var point: Vector2 = map_view.world_to_screen(record.point)
			if _on_screen(point): draw_texture_rect(goods_textures[record.good], Rect2(point - Vector2.ONE * 9, Vector2.ONE * 18), false)
	if label_mode == "Markets":
		for record: Dictionary in market_records:
			if int(data.visibility.get(record.province, 0)) < 1: continue
			var point := _point(record.province)
			if not _on_screen(point): continue
			draw_colored_polygon(PackedVector2Array([point + Vector2(0, -9), point + Vector2(9, 0), point + Vector2(0, 9), point + Vector2(-9, 0)]), Color("#e9c473"))
			draw_polyline(PackedVector2Array([point + Vector2(0, -9), point + Vector2(9, 0), point + Vector2(0, 9), point + Vector2(-9, 0), point + Vector2(0, -9)]), Color("#242b31"), 2.0, true)

# At atlas scale the province colours communicate the goods. Drawing up to
# 7,889 fixed-size icons there hid the entire geography. Keep the centres
# of trade on the chart; fade individual goods in at the regional scale.
func _draw_regional_economy() -> void:
	var goods := label_mode == "Trade goods"
	var detail := smoothstep(0.58, 1.38, map_view.zoom)
	if goods and detail < 0.01: return
	var alpha := detail if goods else 1.0
	var radius := lerpf(6.5, 9.0, detail)
	var protected := _name_blockers()
	var capitals := {}
	if show_capitals:
		for id: String in capital_emblems.active_seats():
			if int(data.visibility.get(id, 0)) < 2: continue
			var seat := _point(id)
			if not _on_screen(seat): continue
			capitals[id] = true
			protected.append(Rect2(seat - Vector2.ONE * 8, Vector2.ONE * 16))
	for card: Dictionary in recruitment.records: protected.append(card.rect.grow(3))
	for card: Dictionary in construction.records: protected.append(card.rect.grow(3))
	var used := {}
	var diameter := radius * 2.0
	var modulate_icon := Color(1.0, 1.0, 1.0, alpha)
	for record: Dictionary in _visible_goods() if goods else market_records:
		var id: String = record.province
		if int(data.visibility.get(id, 0)) < 1: continue
		var point := _point(id)
		if not _on_screen(point): continue
		var box := Rect2(point - Vector2.ONE * radius, Vector2.ONE * diameter)
		if capitals.has(id):
			# The city star and the local economy share an anchor. Prefer a
			# short offset with a leader, never stack a coin on the star.
			var found := false
			for axis: Vector2 in [Vector2.RIGHT, Vector2.LEFT, Vector2.DOWN, Vector2.UP]:
				var alternate := Rect2(box.position + axis * (radius + 12.0), box.size)
				if _symbol_fits(alternate, protected, used):
					box = alternate
					found = true
					break
			if not found: continue
			var direction := (box.get_center() - point).normalized()
			draw_line(point + direction * 7.0, box.get_center(), Color(0.97, 0.8, 0.43, alpha), 1.1, true)
		elif not _symbol_fits(box, protected, used):
			continue
		var pixel := box.get_center()
		var cell := Vector2i((pixel / 24.0).floor())
		if not used.has(cell): used[cell] = []
		used[cell].append(box)
		if goods:
			draw_texture_rect(goods_textures[record.good], box, false, modulate_icon)
		else:
			draw_circle(pixel, radius + 1.5, Color("#1b2326"), true, -1, true)
			draw_circle(pixel, radius, Color("#f6d990"), true, -1, true)
			draw_circle(pixel, radius - 1.8, Color("#b17c34"), true, -1, true)
			draw_rect(Rect2(pixel - Vector2.ONE * 3, Vector2.ONE * 6), Color("#fbe6ad"))
			draw_rect(Rect2(pixel - Vector2.ONE * 2, Vector2.ONE * 4), Color("#262423"))

func _symbol_fits(box: Rect2, obstacles: Array[Rect2], used: Dictionary) -> bool:
	for other: Rect2 in obstacles:
		if other.intersects(box): return false
	var cell := Vector2i((box.get_center() / 24.0).floor())
	var padded := box.grow(3.0)
	for x in range(cell.x - 1, cell.x + 2):
		for y in range(cell.y - 1, cell.y + 2):
			var key := Vector2i(x, y)
			if not used.has(key): continue
			for other: Rect2 in used[key]:
				if padded.intersects(other): return false
	return true

func _on_screen(point: Vector2, margin: float = 25.0) -> bool:
	return Rect2(Vector2.ZERO, size).grow(margin).has_point(point)

func _sprite(kind: String, point: Vector2, pixels: float, color: Color) -> void:
	if sprite_cache.has(kind):
		draw_texture_rect(sprite_cache[kind], Rect2(point - Vector2.ONE * pixels / 2.0, Vector2.ONE * pixels), false, color)

func _draw() -> void:
	static_labels.drawn_records.clear()
	# Settlement meshes are child nodes, independent of the tactical layer.
	if borders_only or data == null or map_view == null:
		army_hit_boxes = []
		battle_hit_boxes = []
		return
	var empty_armies := army_markers.defer_empty_draw(self)
	if empty_armies: army_hit_boxes = []
	else: refresh_army_layout()
	recruitment.build(self)
	construction.build(self)
	var names := name_opacities()
	if names.x > .001:
		_flush_country_names()
		for records: Array in country_centers.values():
			for record: Dictionary in records: _draw_cached_label(record, names.x)
	var province_text: bool = label_mode == "Provinces" and map_view.zoom >= 4.0
	var area_text: bool = label_mode == "Areas" and map_view.zoom >= 2.0
	if names.y > .001 or province_text or area_text:
		var obstacles := _name_blockers()
		for card: Dictionary in recruitment.records: obstacles.append(card.rect.grow(4))
		for card: Dictionary in construction.records: obstacles.append(card.rect.grow(4))
		if show_capitals:
			for id: String in capital_emblems.seats:
				if int(data.visibility.get(id, 0)) < 2: continue
				var point := _point(id)
				if _on_screen(point): obstacles.append(Rect2(point - Vector2.ONE * 8, Vector2.ONE * 16))
		if names.y > .001:
			static_labels.draw(self, static_labels.provinces, names.y, obstacles, true)
		elif province_text: static_labels.draw(self, static_labels.provinces, 1.0, obstacles)
		else: static_labels.draw(self, static_labels.areas, 1.0, obstacles)
	recruitment.draw_leaders(self)
	construction.draw_leaders(self)
	_draw_tactical()
	if not empty_armies: army_markers.draw_prepared(self)
	# Stacked army leaders and march trails must pass behind the battle seal.
	for battle: Dictionary in battle_hit_boxes:
		army_markers.draw_battle(self,battle)
	recruitment.draw(self)
	construction.draw(self)
	if selection_box.has_area():
		draw_rect(selection_box, Color(0.3, 0.9, 0.5, 0.13))
		draw_rect(selection_box, Color(0.5, 1.0, 0.65, 0.9), false, 1.5)

func name_opacities() -> Vector2:
	if not show_country_names or label_mode not in NAME_MODES or map_view == null: return Vector2.ZERO
	# Stagger the two inks. A province and its parent realm can legitimately
	# use the same dry ground; never print them on top of each other.
	var middle := lerpf(NAME_FADE_START, NAME_FADE_END, 0.32)
	return Vector2(1.0 - smoothstep(NAME_FADE_START, middle, map_view.zoom),
			.64 * smoothstep(middle, NAME_FADE_END, map_view.zoom))

func _name_blockers() -> Array[Rect2]:
	var blockers: Array[Rect2] = []
	for item: Dictionary in army_hit_boxes: blockers.append(item.rect.grow(3))
	if army_markers._dormant == null:
		for item: Dictionary in army_markers.forecasts: blockers.append(item.rect.grow(4))
	for item: Dictionary in tactical_records:
		var id := str(item.get("province", ""))
		if item.get("kind", "") == "battle" and data.centers.has(id) and int(data.visibility.get(id, 0)) >= 2:
			blockers.append(Rect2(_point(id) + Vector2(-45,-56),Vector2(90,48)))
	return blockers

func sync_march_clock(clock: Timer, day: int, visible_armies: Array) -> void:
	if not marches.enabled():
		return
	marches.sync_clock(clock, day, visible_armies)
	set_process(not borders_only and marches.is_running())

func _process(_delta: float) -> void:
	if show_armies and is_visible_in_tree() and marches.advance() and army_markers.advance_march():
		queue_redraw()

func army_location(id: String) -> Vector2:
	# Roads and ferry legs meet at the original village junction. Only
	# its residential roofs are offset to the adjacent surveyed pad.
	if marches.enabled() and not _island_towns.has(id) and settlement_sites.has(id):
		var site := settlement_site(id)
		return map_view.world_to_screen(Vector2(site[2],site[3]))
	return _point(id)

func refresh_army_layout() -> void:
	if borders_only:
		army_hit_boxes = []
		return
	army_markers.build(self)
	army_hit_boxes = army_markers.hit_boxes()

func pick_army(point: Vector2) -> String:
	refresh_army_layout()
	for index in range(army_hit_boxes.size() - 1, -1, -1):
		var entry: Dictionary = army_hit_boxes[index]
		if entry["rect"].has_point(point):
			return entry["id"]
	return ""

func pick_battle(point: Vector2) -> String:
	if borders_only: return ""
	for item: Dictionary in battle_hit_boxes:
		if item.rect.has_point(point): return str(item.province)
	return ""

static func smooth_route(points: PackedVector2Array) -> PackedVector2Array:
	if points.size()<2:return points
	if points.size()==2:
		var delta:=points[1]-points[0]
		var control: Vector2=(points[0]+points[1])*0.5+delta.normalized().orthogonal()*minf(14,delta.length()*0.08)
		var arc:=PackedVector2Array()
		for step in range(13):
			var t:=step/12.0
			arc.append(points[0]*(1-t)*(1-t)+control*2*(1-t)*t+points[1]*t*t)
		return arc
	var result:=PackedVector2Array([points[0]])
	for i in range(1,points.size()-1):
		var corner:=points[i]
		var before: Vector2=corner.lerp(points[i-1],0.2)
		var after: Vector2=corner.lerp(points[i+1],0.2)
		result.append(before)
		for step in range(1,9):
			var t:=step/8.0
			result.append(before*(1-t)*(1-t)+corner*2*(1-t)*t+after*t*t)
	result.append(points[-1]);return result

func pick_siege(point: Vector2) -> String:
	for pin: Dictionary in tactical_records:
		var id:=str(pin.get("province",""))
		if pin.get("kind")!="siege" or not data.centers.has(id) or int(data.visibility.get(id,0))<2:continue
		if point.distance_to(_point(id)+Vector2(14,-12))<=12:return id
	return ""
