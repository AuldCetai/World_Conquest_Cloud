extends RefCounted
## Immutable names and fitting metrics, built once per map. Ownership, fog,
## camera and mode changes only select cached records; they never relayout.
var provinces: Array = []
var areas: Array = []
var builds := 0
var build_usec := 0
const CELL_SIZE := 128.0
var _province_cells: Dictionary = {}
var _area_cells: Dictionary = {}

func build(overlay: Control, budget = null) -> void:
	var started := Time.get_ticks_usec()
	builds += 1
	provinces.clear(); areas.clear()
	var groups: Dictionary = {}
	var height: float = overlay.font.get_height(16)
	var ascent: float = overlay.font.get_ascent(16)
	for id: String in overlay.data.province_ids:
		if budget != null:
			await budget.yield_if_needed(overlay.get_tree())
			if budget.cancelled: return
		if overlay.data.is_water(id): continue
		var province: Dictionary = overlay.data.provinces[id]
		var record := _record(overlay, str(province.get("name", id)), [id], 4.0, height, ascent)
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

func _record(overlay: Control, text: String, ids: Array, threshold: float, height: float, ascent: float) -> Dictionary:
	# Fit in the largest member's interior rather than an area bounding box that
	# could bridge water, a foreign area or a concavity. Containment is exact.
	var anchor: String = ids[0]
	for id: String in ids:
		if overlay.data.bounds[id].get_area() > overlay.data.bounds[anchor].get_area(): anchor = id
	var point: Vector2 = overlay.data.centers[anchor]
	var box: Rect2 = overlay.data.bounds[anchor]
	var metric: Vector2 = overlay.font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, 16)
	var fit := minf(box.size.x * .8 / maxf(metric.x, 1), box.size.y * .6 / maxf(height, 1))
	if maxf(threshold, 11.0 / maxf(16 * fit, .001)) > 16:
		return {}
	overlay._label_geometry(anchor)
	var support := [anchor]
	for attempt in range(10):
		var minimum := maxf(threshold, 11.0 / maxf(16 * fit, .001))
		if minimum > 16:
			return {}
		var extent := Vector2(metric.x, height) * fit
		var rect := Rect2(point - extent / 2, extent)
		var quad := PackedVector2Array([rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y)])
		if overlay.country_layout.covered(quad, support):
			return {"text": text, "point": point, "scale": fit, "size": metric, "ascent": ascent, "height": height, "min_zoom": minimum, "ids": ids.duplicate()}
		fit *= .8
	return {}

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
	var cells: Dictionary = _province_cells if overlay.label_mode == "Provinces" else _area_cells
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

func draw(overlay: Control, records: Array) -> void:
	for record: Dictionary in visible_records(overlay, records):
		var point: Vector2 = overlay.map_view.world_to_screen(record.point)
		var factor: float = minf(1.5, record.scale * overlay.map_view.zoom)
		overlay.draw_set_transform(point, 0, Vector2.ONE * factor)
		var baseline := Vector2(-record.size.x / 2, record.ascent - record.height / 2)
		overlay.draw_string_outline(overlay.font, baseline, record.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, 2, Color("#eee6d4"))
		overlay.draw_string(overlay.font, baseline, record.text, HORIZONTAL_ALIGNMENT_LEFT, -1, 16, Color("#242b31"))
		overlay.draw_set_transform(Vector2.ZERO)
