extends RefCounted
## Immutable names and fitting metrics, built once per map. Ownership, fog,
## camera and mode changes only select cached records; they never relayout.
var provinces: Array = []
var areas: Array = []
var builds := 0
var build_usec := 0
var drawn_records: Array[Dictionary] = []
var font: Font
const BASE_PIXELS := 16
const MAX_SCREEN_PIXELS := 18.0
const MIN_SCREEN_PIXELS := 12.0
const CELL_SIZE := 128.0
var _province_cells: Dictionary = {}
var _area_cells: Dictionary = {}

func build(overlay: Control, budget = null) -> void:
	var started := Time.get_ticks_usec()
	builds += 1
	provinces.clear(); areas.clear()
	if font == null:
		var serif := SystemFont.new()
		serif.font_names = PackedStringArray(["Georgia", "Cambria", "Times New Roman"])
		if overlay.data.scenario.get("id","")=="japan_1400":
			serif.subpixel_positioning=TextServer.SUBPIXEL_POSITIONING_ONE_QUARTER
			serif.hinting=TextServer.HINTING_LIGHT
		font = serif
	var groups: Dictionary = {}
	var height: float = font.get_height(BASE_PIXELS)
	var ascent: float = font.get_ascent(BASE_PIXELS)
	for id: String in overlay.data.province_ids:
		if budget != null:
			await budget.yield_if_needed(overlay.get_tree())
			if budget.cancelled: return
		if overlay.data.is_water(id): continue
		var province: Dictionary = overlay.data.provinces[id]
		var record := _record(overlay, str(province.get("name", id)), [id], 4.0, height, ascent, true)
		if not record.is_empty(): provinces.append(record)
		var area_id := str(province.get("area", province.get("area_id", "")))
		if not area_id.is_empty():
			if not groups.has(area_id): groups[area_id] = []
			groups[area_id].append(id)
	for id: String in groups:
		if budget != null:
			await budget.yield_if_needed(overlay.get_tree())
			if budget.cancelled: return
		var entry: Variant = overlay.data.scenario.get("areas", {}).get(id, {})
		var text := str(entry.get("name", id)) if entry is Dictionary else str(entry)
		var record := _record(overlay, text, groups[id], 2.0, height, ascent)
		if not record.is_empty(): areas.append(record)
	_province_cells = _index(provinces)
	_area_cells = _index(areas)
	build_usec = Time.get_ticks_usec() - started

func _record(overlay: Control, text: String, ids: Array, threshold: float, height: float, ascent: float, search_interior := false) -> Dictionary:
	# Fit in the largest member's interior rather than an area bounding box that
	# could bridge water, a foreign area or a concavity. Containment is exact.
	var anchor: String = ids[0]
	for id: String in ids:
		if overlay.data.bounds[id].get_area() > overlay.data.bounds[anchor].get_area(): anchor = id
	var box: Rect2 = overlay.data.bounds[anchor]
	var metric: Vector2 = font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS)
	var fit := minf(box.size.x * .8 / maxf(metric.x, 1), box.size.y * .6 / maxf(height, 1))
	if maxf(threshold, MIN_SCREEN_PIXELS / maxf(BASE_PIXELS * fit, .001)) > 16:
		return {}
	overlay._label_geometry(anchor)
	var support := [anchor]
	var candidates: Array[Vector2] = [overlay.data.centers[anchor]]
	if search_interior:
		# Historical cities can sit almost on the coastline. Search a few broad
		# interior chords once, rather than centring every name on its city icon.
		for fraction: float in [.5, .35, .65]:
			var origin := Vector2(box.get_center().x, box.position.y + box.size.y * fraction)
			for interval: Vector2 in overlay.country_layout.chords(origin, Vector2.RIGHT, support):
				candidates.append(origin + Vector2((interval.x + interval.y) * .5, 0))
	var best: Dictionary = {}
	var initial := fit
	for point: Vector2 in candidates:
		fit = initial
		for attempt in range(10):
			var minimum := maxf(threshold, MIN_SCREEN_PIXELS / maxf(BASE_PIXELS * fit, .001))
			if minimum > 16 or fit <= float(best.get("scale", 0)): break
			var extent := Vector2(metric.x + 2, height + 2) * fit
			var rect := Rect2(point - extent / 2, extent)
			var quad := PackedVector2Array([rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y)])
			if overlay.country_layout.covered(quad, support):
				best = {"text": text, "point": point, "scale": fit, "size": metric, "ascent": ascent, "height": height, "min_zoom": minimum, "ids": ids.duplicate()}
				break
			fit *= .8
		if float(best.get("scale", 0)) >= initial: break
	return best

func _index(records: Array) -> Dictionary:
	var cells: Dictionary = {}
	for record: Dictionary in records:
		var key := Vector2i(floori(record.point.x / CELL_SIZE), floori(record.point.y / CELL_SIZE))
		if not cells.has(key): cells[key] = []
		cells[key].append(record)
	return cells

func visible_records(overlay: Control, records: Array) -> Array:
	var visible: Array = []
	if records.is_empty(): return visible
	var cells: Dictionary = _area_cells if overlay.label_mode == "Areas" else _province_cells
	var lower: Vector2 = overlay.map_view.screen_to_world(Vector2(-100, -100))
	var upper: Vector2 = overlay.map_view.screen_to_world(overlay.size + Vector2(100, 100))
	for x in range(floori(lower.x / CELL_SIZE), floori(upper.x / CELL_SIZE) + 1):
		for y in range(floori(lower.y / CELL_SIZE), floori(upper.y / CELL_SIZE) + 1):
			for record: Dictionary in cells.get(Vector2i(x, y), []):
				if overlay.map_view.zoom < record.min_zoom: continue
				var point: Vector2 = overlay.map_view.world_to_screen(record.point)
				if not overlay._on_screen(point, 100): continue
				var known := true
				for id: String in record.ids:
					if int(overlay.data.visibility.get(id, 0)) == 0: known = false; break
				if known: visible.append(record)
	return visible

func draw(overlay: Control, records: Array, opacity := 1.0, blockers: Array[Rect2] = [], subtle := false) -> void:
	drawn_records.clear()
	if opacity <= .001: return
	var placed: Array[Rect2] = []
	for record: Dictionary in visible_records(overlay, records):
		var point: Vector2 = overlay.map_view.world_to_screen(record.point)
		var factor: float = minf(MAX_SCREEN_PIXELS / BASE_PIXELS, record.scale * overlay.map_view.zoom)
		var extent: Vector2 = Vector2(record.size.x, record.height) * factor
		var box := Rect2(point - extent / 2, extent).grow(factor)
		if blockers.any(func(other: Rect2): return other.intersects(box)) or placed.any(func(other: Rect2): return other.intersects(box)): continue
		placed.append(box)
		drawn_records.append({"text": record.text, "ids": record.ids, "rect": box, "opacity": opacity, "pixel_size": BASE_PIXELS * factor})
		overlay.draw_set_transform(point, 0, Vector2.ONE * factor)
		var baseline := Vector2(-record.size.x / 2, record.ascent - record.height / 2)
		var outline := Color("#14232a") if subtle else Color("#eee6d4")
		var ink := Color("#e9e3ce") if subtle else Color("#242b31")
		outline.a = opacity * (.45 if subtle else 1.0)
		ink.a = opacity
		overlay.draw_string_outline(font, baseline, record.text, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS, 1, outline)
		overlay.draw_string(font, baseline, record.text, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS, ink)
		overlay.draw_set_transform(Vector2.ZERO)
