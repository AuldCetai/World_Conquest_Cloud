extends RefCounted
const Locale=preload("res://ui/localization.gd")
## Immutable names and fitting metrics, built once per map. Ownership, fog,
## camera and mode changes only select cached records; they never relayout.
var provinces: Array = []
var areas: Array = []
var builds := 0
var build_usec := 0
var drawn_records: Array[Dictionary] = []
var font: Font
var _max_zoom := 16.0
const BASE_PIXELS := 16
const MAX_SCREEN_PIXELS := 18.0
const MIN_SCREEN_PIXELS := 12.0
const CELL_SIZE := 128.0
const GLYPH_STRIDE := 4
var _province_cells: Dictionary = {}
var _area_cells: Dictionary = {}

func build(overlay: Control, budget = null) -> void:
	var started := Time.get_ticks_usec()
	builds += 1
	_max_zoom = preload("res://map/map_data.gd").max_zoom_for(str(overlay.data.scenario.get("id","")))
	provinces.clear(); areas.clear()
	_province_cells.clear()
	_area_cells.clear()
	if font == null:
		font = load("res://Assets/fonts/Sekuya-Regular.ttf") as Font
	var groups: Dictionary = {}
	var height: float = font.get_height(BASE_PIXELS)
	var ascent: float = font.get_ascent(BASE_PIXELS)
	for id: String in overlay.data.province_ids:
		if budget != null:
			await budget.yield_if_needed(overlay.get_tree())
			if budget.cancelled: return
		if overlay.data.is_water(id): continue
		var province: Dictionary = overlay.data.provinces[id]
		var record := _record(overlay, Locale.text(str(province.get("name", id))), [id], 4.0, height, ascent, true)
		if not record.is_empty():
			provinces.append(record)
			_index_record(_province_cells, record)
			if budget != null and provinces.size() % 128 == 0: overlay.queue_redraw()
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
		text = Locale.text(text)
		var record := _record(overlay, text, groups[id], 2.0, height, ascent)
		if not record.is_empty():
			areas.append(record)
			_index_record(_area_cells, record)
			if budget != null and areas.size() % 128 == 0: overlay.queue_redraw()
	build_usec = Time.get_ticks_usec() - started

func _record(overlay: Control, text: String, ids: Array, threshold: float, height: float, ascent: float, search_interior := false) -> Dictionary:
	# Fit in the largest member's interior rather than an area bounding box that
	# could bridge water, a foreign area or a concavity. Containment is exact.
	var anchor: String = ids[0]
	for id: String in ids:
		if overlay.data.bounds[id].get_area() > overlay.data.bounds[anchor].get_area(): anchor = id
	var box: Rect2 = overlay.data.bounds[anchor]
	var metric: Vector2 = font.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS)
	var glyphs := curved_glyphs(text,height,ascent)
	var painted := Rect2()
	for glyph: Dictionary in glyphs:
		var transform := Transform2D(float(glyph.angle),glyph.point)
		var rect := Rect2(Vector2(-glyph.advance/2,-height/2),Vector2(glyph.advance,height)).grow(2)
		var bounds := transform * rect
		painted = bounds if painted.size==Vector2.ZERO else painted.merge(bounds)
	var fitting_size := Vector2(maxf(metric.x,painted.size.x),maxf(height,painted.size.y))
	var fit := minf(box.size.x * .8 / maxf(fitting_size.x, 1), box.size.y * .6 / maxf(fitting_size.y, 1))
	if maxf(threshold, MIN_SCREEN_PIXELS / maxf(BASE_PIXELS * fit, .001)) > _max_zoom:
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
			if minimum > _max_zoom or fit <= float(best.get("scale", 0)): break
			var extent := (fitting_size+Vector2.ONE*4) * fit
			var rect := Rect2(point - extent / 2, extent)
			var quad := PackedVector2Array([rect.position, Vector2(rect.end.x, rect.position.y), rect.end, Vector2(rect.position.x, rect.end.y)])
			if overlay.country_layout.covered(quad, support):
				best = {"text": text, "point": point, "scale": fit, "size": fitting_size, "ascent": ascent, "height": height, "min_zoom": minimum, "ids": ids.duplicate()}
				break
			fit *= .8
		if float(best.get("scale", 0)) >= initial: break
	if not best.is_empty():
		best.glyphs = _pack_glyphs(glyphs)
	return best

func curved_glyphs(text: String, height: float, _ascent: float) -> Array[Dictionary]:
	var result: Array[Dictionary]=[]
	var width:=font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,BASE_PIXELS).x
	var sag:=minf(height*.32,width*.055)
	var previous:=0.0
	for i in text.length():
		var end:=font.get_string_size(text.substr(0,i+1),HORIZONTAL_ALIGNMENT_LEFT,-1,BASE_PIXELS).x
		var advance:=end-previous
		var x:float=(previous+end)/2-width/2
		var y:=4*sag*x*x/maxf(width*width,1)-sag/2
		var angle:=atan(8*sag*x/maxf(width*width,1))
		result.append({"character":text[i],"advance":advance,"point":Vector2(x,y),"angle":angle})
		previous=end
	return result

func _pack_glyphs(glyphs: Array) -> PackedFloat64Array:
	# Keep the original precision of the angle and advance. Each glyph
	# corresponds to exactly one character of the already retained name.
	var metrics := PackedFloat64Array()
	metrics.resize(glyphs.size() * GLYPH_STRIDE)
	for i in glyphs.size():
		var glyph: Dictionary = glyphs[i]
		var offset := i * GLYPH_STRIDE
		metrics[offset] = glyph.point.x
		metrics[offset + 1] = glyph.point.y
		metrics[offset + 2] = glyph.angle
		metrics[offset + 3] = glyph.advance
	return metrics

func _index(records: Array) -> Dictionary:
	var cells: Dictionary = {}
	for record: Dictionary in records:
		_index_record(cells, record)
	return cells

func _index_record(cells: Dictionary, record: Dictionary) -> void:
	# Publish incrementally in paint order. Avoid a single indexing spike
	# once all six thousand names have been measured.
	if record.glyphs is Array:
		record.glyphs = _pack_glyphs(record.glyphs)
	var key := Vector2i(floori(record.point.x / CELL_SIZE), floori(record.point.y / CELL_SIZE))
	if not cells.has(key): cells[key] = []
	cells[key].append(record)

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

func _intersects(box: Rect2, obstacles: Array[Rect2]) -> bool:
	for other: Rect2 in obstacles:
		if other.intersects(box): return true
	return false

func draw(overlay: Control, records: Array, opacity := 1.0, blockers: Array[Rect2] = [], subtle := false) -> void:
	drawn_records.clear()
	if opacity <= .001: return
	var placed: Array[Rect2] = []
	for record: Dictionary in visible_records(overlay, records):
		var point: Vector2 = overlay.map_view.world_to_screen(record.point)
		var factor: float = minf(MAX_SCREEN_PIXELS / BASE_PIXELS, record.scale * overlay.map_view.zoom)
		var extent: Vector2 = record.size * factor
		var box := Rect2(point - extent / 2, extent).grow(factor)
		if _intersects(box, blockers) or _intersects(box, placed): continue
		placed.append(box)
		drawn_records.append({"text": record.text, "ids": record.ids, "rect": box, "opacity": opacity, "pixel_size": BASE_PIXELS * factor})
		var outline := Color("#14232a")
		var ink := Color.WHITE
		outline.a = opacity * (.45 if subtle else 1.0)
		ink.a = opacity
		var metrics: PackedFloat64Array = record.glyphs
		var text: String = record.text
		for i in text.length():
			var offset := i * GLYPH_STRIDE
			var glyph_point := Vector2(metrics[offset], metrics[offset + 1])
			var character: String = text[i]
			overlay.draw_set_transform(point + glyph_point * factor, metrics[offset + 2], Vector2.ONE * factor)
			var baseline := Vector2(-metrics[offset + 3] / 2, record.ascent - record.height / 2)
			overlay.draw_string_outline(font, baseline, character, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS, 1, outline)
			overlay.draw_string(font, baseline, character, HORIZONTAL_ALIGNMENT_LEFT, -1, BASE_PIXELS, ink)
		overlay.draw_set_transform(Vector2.ZERO)
