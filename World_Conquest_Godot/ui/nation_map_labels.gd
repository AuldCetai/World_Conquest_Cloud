extends RefCounted
## Screen-space labels for the Japanese country atlas. Cache while the camera is still.

const DIRECTIONS := [Vector2.RIGHT, Vector2.LEFT, Vector2.UP, Vector2.DOWN,
	Vector2(.82, -.57), Vector2(-.82, -.57), Vector2(.82, .57), Vector2(-.82, .57)]
var labels: Array[Dictionary] = []
var provinces: Array[Dictionary] = []
var _rect := Rect2()
var _size := Vector2.ZERO
var _font: Font
var _font_size: int
var _province_text_sizes: Dictionary = {}
var _language := ""

func _clear(box: Rect2, tag: String, anchors: Dictionary, bounds: Rect2) -> bool:
	if not bounds.encloses(box): return false
	var padded := box.grow(2)
	for row in labels:
		if padded.intersects(row.box): return false
	for other: String in anchors:
		if other != tag and padded.has_point(anchors[other]): return false
	return true

func _outside(row: Dictionary, anchors: Dictionary, bounds: Rect2, owner_at: Callable) -> Rect2:
	var best := Rect2()
	var best_cost := INF
	for radius in range(0, ceili(bounds.size.length()), 10):
		if radius > best_cost + 8.0: break
		for direction: Vector2 in DIRECTIONS:
			var offset: Vector2 = direction * (row.size * .5 + Vector2.ONE * (radius + 5))
			var box := Rect2(row.anchor + offset - row.size * .5, row.size)
			box.position = box.position.clamp(bounds.position, bounds.end - box.size).round()
			if not _clear(box, row.tag, anchors, bounds): continue
			var owner: String = owner_at.call(box.get_center())
			var water_penalty := 0.0 if owner.is_empty() or owner == row.tag else 45.0
			var cost: float = box.get_center().distance_to(row.anchor) + water_penalty
			if cost < best_cost:
				best_cost = cost
				best = box
	if best.has_area(): return best
	# Tight clusters at a clipped edge can exhaust all eight radial directions.
	for y in range(ceili(bounds.position.y), floori(bounds.end.y - row.size.y) + 1, 5):
		for x in range(ceili(bounds.position.x), floori(bounds.end.x - row.size.x) + 1, 7):
			var box := Rect2(Vector2(x, y), row.size)
			var cost: float = box.get_center().distance_squared_to(row.anchor)
			if cost < best_cost and _clear(box, row.tag, anchors, bounds):
				best_cost = cost
				best = box
	return best

func _overview(rows: Array[Dictionary], anchors: Dictionary, bounds: Rect2, owner_at: Callable) -> void:
	# Fan labels out to either coastline. Maintaining latitude order keeps the
	# densely packed Kansai holdings traceable at the full-archipelago scale.
	for row in rows:
		var weighted_x := 0.0
		var weight_sum := 0.0
		for other in rows:
			var weight := exp(-absf(row.anchor.y - other.anchor.y) / 18.0)
			weighted_x += other.anchor.x * weight
			weight_sum += weight
		row.west_offset = row.anchor.x - weighted_x / weight_sum
	rows.sort_custom(func(a, b): return a.west_offset < b.west_offset)
	var split := ceili(rows.size() * .5)
	for side in 2:
		var bank := rows.slice(0, split) if side == 0 else rows.slice(split)
		if bank.is_empty(): continue
		bank.sort_custom(func(a, b): return a.anchor.y < b.anchor.y if a.anchor.y != b.anchor.y else a.tag < b.tag)
		var height: float = bank[0].size.y
		var spacing := minf(height + 4.0, (bounds.size.y - height) / maxi(1, bank.size() - 1))
		var next_y := bounds.position.y
		for row in bank:
			row.y = maxf(row.anchor.y - height * .5, next_y)
			next_y = row.y + spacing
		next_y = bounds.end.y - height
		for i in range(bank.size() - 1, -1, -1):
			var row: Dictionary = bank[i]
			row.y = roundf(minf(row.y, next_y))
			next_y = row.y - spacing
		for row in bank:
			var y: float = row.y + height * .5
			var coast: float = row.anchor.x
			var x0 := floori(maxf(bounds.position.x, _rect.position.x))
			var x1 := ceili(minf(bounds.end.x, _rect.end.x))
			for x in range(x0, x1, 5):
				if not owner_at.call(Vector2(x, y)).is_empty():
					coast = minf(coast, x) if side == 0 else maxf(coast, x)
			var x: float = coast - 10 - row.size.x if side == 0 else coast + 10
			var box := Rect2(Vector2(clampf(x, bounds.position.x, bounds.end.x - row.size.x), row.y).round(), row.size)
			# Allow a little more seaward space for a protruding headland.
			for step in 24:
				if _clear(box, row.tag, anchors, bounds): break
				box.position.x = clampf(box.position.x + (-5 if side == 0 else 5), bounds.position.x, bounds.end.x - box.size.x)
			if not _clear(box, row.tag, anchors, bounds):
				box = _outside(row, anchors, bounds, owner_at)
			if box.has_area():
				row.box = box
				row.callout = true
				labels.append(row)

func _fits(box: Rect2, id: String, sample_id: Callable) -> bool:
	# Test through the interior too, so lettering cannot span a narrow bay.
	for x in range(2, ceili(box.size.x) - 1, 4):
		for y: float in [.12, .5, .88]:
			if sample_id.call(box.position + Vector2(x, box.size.y * y)) != id: return false
	return true

func _province_names(sites: Dictionary, catalog: Dictionary, bounds: Rect2, province_at: Callable) -> void:
	for id: String in sites:
		var title := preload("res://ui/localization.gd").text(str(catalog[id].get("name", id)))
		for sample: Array in sites[id]:
			var point := _rect.position + Vector2(sample[0], sample[1]) * _rect.size
			if not bounds.has_point(point): continue
			var pixels := clampi(roundi(float(sample[2]) * _rect.size.x * .58), 11, 16)
			var key := "%s/%d" % [title, pixels]
			if not _province_text_sizes.has(key):
				_province_text_sizes[key] = _font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels).ceil()
			var measure: Vector2 = _province_text_sizes[key]
			var box := Rect2((point - measure / 2).round(), measure)
			if not bounds.encloses(box): continue
			if labels.any(func(r): return r.box.grow(3).intersects(box)): continue
			if provinces.any(func(r): return r.box.grow(2).intersects(box)): continue
			if maxf(measure.x, measure.y) * .5 + 2.0 > float(sample[2]) * _rect.size.x and not _fits(box, id, province_at): continue
			provinces.append({"id":id, "title":title, "box":box, "pixels":pixels})
			break

func layout(rect: Rect2, size: Vector2, preview: Dictionary, catalog: Dictionary,
		detailed: bool, owner_at: Callable, province_at: Callable) -> void:
	var language: String=preload("res://ui/localization.gd").language
	if rect == _rect and size == _size and _language==language: return
	_language=language
	_rect = rect
	_size = size
	labels.clear()
	provinces.clear()
	_font = ThemeDB.fallback_font
	_font_size = clampi(roundi(size.y / 33), 12, 16)
	var bounds := Rect2(Vector2.ZERO, size).grow(-3)
	var anchors: Dictionary = {}
	var pending: Array[Dictionary] = []
	for tag: String in preview.label_sites:
		# A visible island or holding can carry the name if the main holding is offscreen.
		var anchor := Vector2.ZERO
		var radius := -1.0
		for sample: Array in preview.label_sites[tag]:
			var p := rect.position + Vector2(sample[0], sample[1]) * rect.size
			if not bounds.has_point(p): continue
			anchor = p
			radius = float(sample[2]) * rect.size.x
			break
		if radius < 0: continue
		anchors[tag] = anchor
		# A preview can have an interior label site without a capital marker.
		var capital: Array = preview.get("country_points",{}).get(tag,[])
		anchors[tag + "/capital"] = rect.position + Vector2(capital[0],capital[1])*rect.size if capital.size()==2 else anchor
		var title := preload("res://ui/localization.gd").text(str(catalog.countries[tag].get("short_name", catalog.countries[tag].name)))
		var width := ceilf(_font.get_string_size(title, HORIZONTAL_ALIGNMENT_LEFT, -1, _font_size).x)
		pending.append({"tag":tag, "title":title, "anchor":anchor, "radius":radius,
			"size":Vector2(width + 8, ceilf(_font.get_height(_font_size)) + 2)})
	pending.sort_custom(func(a, b): return a.radius > b.radius if a.radius != b.radius else a.tag < b.tag)
	var external: Array[Dictionary] = []
	for row in pending:
		var box := Rect2((row.anchor - row.size * .5).round(), row.size)
		var cap_key: String = row.tag + "/capital"
		var capital: Vector2 = anchors[cap_key]
		anchors.erase(cap_key)
		var direct := _clear(box, row.tag, anchors, bounds)
		if direct: direct = _fits(box, row.tag, owner_at)
		if detailed and not direct:
			# As the camera enters the territory, move the name onto another
			# visible interior site instead of carrying a callout into close-up.
			for sample: Array in preview.label_sites[row.tag]:
				var p := rect.position + Vector2(sample[0], sample[1]) * rect.size
				box = Rect2((p - row.size * .5).round(), row.size)
				if not _clear(box, row.tag, anchors, bounds) or not _fits(box, row.tag, owner_at): continue
				row.anchor = p
				direct = true
				break
		anchors[cap_key] = capital
		if direct:
			row.box = box
			row.callout = false
			labels.append(row)
		else:
			external.append(row)
	if detailed:
		# On narrow islands even at maximum zoom the name may be wider
		# than the land. Keep a clickable label over nearby water.
		for row in external:
			var seat: String = catalog.countries[row.tag].get("capital_province","")
			if not catalog.provinces.get(seat,{}).has("region_pack"): continue
			var label := _outside(row, anchors, bounds, owner_at)
			if label.has_area():
				row.box = label
				row.callout = true
				labels.append(row)
		_province_names(preview.get("province_label_sites", {}), catalog.provinces, bounds, province_at)
		return
	if catalog.countries.has("JMNG"):
		# The original fan-out assumed Japan occupied the entire width.
		# Keep local callouts short on a continental chart. Small countries
		# stay clickable by shape, search or their regional zoom button.
		for row in external:
			if row.radius<3.8 and rect.size.y<size.y*1.75: continue
			var label := _outside(row,anchors,bounds,owner_at)
			if label.has_area() and label.get_center().distance_to(row.anchor) <= 95.:
				row.box = label
				row.callout = true
				labels.append(row)
		return
	if external.size() > 19 and rect.size.y <= size.y * 1.12:
		_overview(external, anchors, bounds, owner_at)
		return
	for row in external:
		var box := _outside(row, anchors, bounds, owner_at)
		if box.has_area():
			row.box = box
			row.callout = true
			labels.append(row)

func tag_at(position: Vector2) -> String:
	for row in labels:
		if row.box.has_point(position): return row.tag
	return ""

func draw(canvas: Control, selected: String) -> void:
	var ink := Color("#122830")
	for row in provinces:
		var baseline: Vector2 = row.box.position + Vector2(0, _font.get_ascent(row.pixels))
		canvas.draw_string_outline(_font, baseline, row.title, HORIZONTAL_ALIGNMENT_LEFT, -1, row.pixels, 3, Color("#f0e6ca"))
		canvas.draw_string(_font, baseline, row.title, HORIZONTAL_ALIGNMENT_LEFT, -1, row.pixels, Color("#243039"))
	for row in labels:
		if not row.callout: continue
		var box: Rect2 = row.box
		var anchor: Vector2 = row.anchor
		var end := anchor.clamp(box.position, box.end)
		canvas.draw_line(anchor, end, ink, 3.2, true)
		canvas.draw_line(anchor, end, Color("#f1e4bf"), 1.15, true)
		canvas.draw_circle(anchor, 2.8, ink, true, -1, true)
		canvas.draw_circle(anchor, 1.55, Color("#ffdf86"), true, -1, true)
	for row in labels:
		var box: Rect2 = row.box
		var active: bool = row.tag == selected
		if row.callout:
			canvas.draw_rect(box, Color("#142b35ee"))
			canvas.draw_rect(box, Color("#f1c96a") if active else Color("#72909a"), false, 1)
		var pos := box.position + Vector2(4, roundf((box.size.y - _font.get_height(_font_size)) * .5 + _font.get_ascent(_font_size)))
		canvas.draw_string_outline(_font, pos, row.title, HORIZONTAL_ALIGNMENT_LEFT, -1, _font_size, 3, ink)
		canvas.draw_string(_font, pos, row.title, HORIZONTAL_ALIGNMENT_LEFT, -1, _font_size,
			Color("#ffde83") if active else Color("#fff9e9"))
