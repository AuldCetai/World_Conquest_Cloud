extends RefCounted
## At most five national orders, grouped at their actual training towns.
## Screen-space placement follows army layout, never displacing its hit boxes.
const Training = preload("res://ui/japan_training.gd")
const Badge = preload("res://map/japan_army_badge.gd")
const GOLD := Color("#ebc881")
const PAUSED := Color("#ff9d83")
const TEAL := Color("#79e0d1")
const PAPER := Color("#fff3d4")
const INK := Color("#091c27")
var _badge: Badge
var _player := ""
var sites := {}
var records: Array[Dictionary] = []

func clear() -> void:
	_player = ""
	sites.clear()
	records.clear()

func update(overlay: Control, state: Dictionary) -> bool:
	var switched: bool = _player != overlay.player_tag
	if switched:
		clear()
		_player = overlay.player_tag
	if not state.has("military"): return switched
	var military: Dictionary = state.military
	var next := {}
	for order: Dictionary in Training.orders(military):
		var id := str(order.province)
		if not next.has(id): next[id] = []
		if order.has("reinforce_army"):
			order.target = "Field army"
			for army: Dictionary in military.get("armies", []):
				if str(army.get("army_id", "")) == str(order.reinforce_army):
					order.target = str(army.get("name", "Field army"))
					break
		next[id].append(order)
	if next == sites: return switched
	sites = next
	# Keep the last drawn positions for hover while the daily refresh is queued.
	# Removed sites must stop receiving input immediately.
	if not records.is_empty():
		records = records.filter(func(card: Dictionary): return sites.has(card.province))
	return true

func visible_at(overlay: Control, id: String) -> bool:
	return overlay.show_armies and not _player.is_empty() and _player == overlay.player_tag \
		and sites.has(id) and overlay.data.owner(id) == _player and overlay.data.centers.has(id) \
		and int(overlay.data.visibility.get(id, 0)) == 2

func pick(overlay: Control, point: Vector2) -> String:
	for record: Dictionary in records:
		if record.rect.has_point(point) and visible_at(overlay, record.province):
			return record.province
	return ""

func summary(id: String) -> String:
	var lines := PackedStringArray()
	for order: Dictionary in sites.get(id, []):
		var title := "%s ×%d" % [order.name, order.remaining]
		if order.waiting:
			lines.append(title + "   ·   Queued")
			continue
		lines.append("%s   ·   %d/%d training days" % [title, order.training_days, order.days])
		if order.has("target"):
			lines.append("→ %s   ·   Supply %.0f%%" % [order.target, order.supply * 100])
		if not order.reason.is_empty():
			lines.append("Paused   ·   " + order.reason)
		else:
			lines.append("Next regiment in %d %s at current rates" % [order.eta, "day" if order.eta == 1 else "days"])
	return "\n".join(lines)

func _width(text: String, pixels: int) -> float:
	return ceilf(_badge.face.get_string_size(text, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels).x)

func _content(overlay: Control, id: String, compact: bool) -> Dictionary:
	var order: Dictionary = sites[id][0]
	var blocked: bool = not order.reason.is_empty()
	var accent := PAUSED if blocked else GOLD if order.waiting else TEAL
	var eta := "Hold" if blocked else "Wait" if order.waiting else "%dd" % order.eta
	var heading := ""
	var title: String = order.code if compact else order.name
	if not compact or order.remaining > 1: title += " ×%d" % order.remaining
	var extra := 0
	for index in range(1, sites[id].size()): extra += int(sites[id][index].remaining)
	if extra: title += " +%d" % extra
	if not compact:
		var status := "Reinforcing" if order.has("target") else "Training"
		heading = "%s   ·   %s" % [overlay.data.provinces[id].get("name", id), status]
		eta = "Paused" if blocked else "Queued" if order.waiting else "%d %s" % [order.eta, "day" if order.eta == 1 else "days"]
	var timer_width := _width(eta, 13) + 10.0
	var pixels := 13 if compact else 15
	var width := _width(title, pixels) + timer_width + 39.0
	if not compact: width = maxf(width, _width(heading, 12) + 35.0)
	return {"province":id, "heading":heading, "title":title, "compact":compact, "pixels":pixels,
		"eta":eta, "eta_width":timer_width, "progress":order.progress, "accent":accent,
		"size":Vector2(width, 29 if compact else 46)}

func _place(anchor: Vector2, dimensions: Vector2, bounds: Rect2, reserved: Array[Rect2], rings: int) -> Rect2:
	if bounds.size.x < dimensions.x or bounds.size.y < dimensions.y: return Rect2()
	for ring in rings:
		var distance := 19.0 + ring * (dimensions.y + 7.0)
		var up := Vector2(-dimensions.x * .5, -dimensions.y - distance)
		var down := Vector2(up.x, distance)
		for offset: Vector2 in [up, down, Vector2(distance, -dimensions.y * .5), Vector2(-dimensions.x - distance, -dimensions.y * .5),
				up + Vector2.RIGHT * dimensions.x * .55, up + Vector2.LEFT * dimensions.x * .55,
				down + Vector2.RIGHT * dimensions.x * .55, down + Vector2.LEFT * dimensions.x * .55]:
			var top_left := (anchor + offset).clamp(bounds.position, bounds.end - dimensions).round()
			var rect := Rect2(top_left, dimensions)
			var free := true
			for occupied: Rect2 in reserved:
				if rect.intersects(occupied):
					free = false
					break
			if free: return rect
	return Rect2()

func build(overlay: Control) -> void:
	records.clear()
	if sites.is_empty() or not overlay.show_armies: return
	var map = overlay.map_view
	var area: Rect2 = map.visible_map_rect()
	var anchors := {}
	for id: String in sites:
		if not visible_at(overlay, id): continue
		var anchor: Vector2 = overlay.army_location(id)
		if area.has_point(anchor): anchors[id] = anchor
	if anchors.is_empty(): return
	if _badge == null: _badge = Badge.new()
	var reserved: Array[Rect2] = overlay._name_blockers()
	for point: Vector2 in anchors.values(): reserved.append(Rect2(point - Vector2.ONE * 14, Vector2.ONE * 28))
	for marker: Dictionary in overlay.tactical_records:
		var id := str(marker.get("province", ""))
		if marker.kind in ["fort", "siege"] and overlay.data.centers.has(id) and int(overlay.data.visibility.get(id, 0)) == 2:
			reserved.append(Rect2(overlay._point(id) - Vector2(26, 23), Vector2(52, 23)))
	if map.has_meta("minimap"):
		var mini := map.get_meta("minimap") as Control
		if is_instance_valid(mini) and mini.is_visible_in_tree() and mini.get_viewport() == map.get_viewport():
			var local: Transform2D = map.get_global_transform().affine_inverse() * mini.get_global_transform()
			reserved.append((local * Rect2(Vector2.ZERO, mini.size)).grow(4))
	for id: String in anchors:
		for compact: bool in [true] if map.zoom < 3.5 else [false, true]:
			var card := _content(overlay, id, compact)
			var rect := _place(anchors[id], card.size, area.grow(-5), reserved, 12 if compact else 3)
			if not rect.has_area(): continue
			reserved.append(rect.grow(6))
			card.rect = rect
			card.anchor = anchors[id]
			records.append(card)
			break

func draw_leaders(overlay: Control) -> void:
	for card: Dictionary in records:
		var anchor: Vector2 = card.anchor
		var end := anchor.clamp(card.rect.position, card.rect.end)
		var start := anchor.move_toward(end, 7)
		overlay.draw_line(start, end, INK, 3.5, true)
		overlay.draw_line(start, end, card.accent, 1.5, true)
		overlay.draw_circle(start, 3.4, INK, true, -1, true)
		overlay.draw_circle(start, 2.2, card.accent, true, -1, true)

func _flag(overlay: Control, at: Vector2, accent: Color) -> void:
	# A raised nobori with a plus sign distinguishes training from a mobile army.
	overlay.draw_line(at + Vector2(0, -9), at + Vector2(0, 9), GOLD, 2)
	overlay.draw_circle(at + Vector2(0, -9), 1.6, PAPER)
	overlay.draw_rect(Rect2(at + Vector2(2, -8), Vector2(12, 14)), accent)
	overlay.draw_rect(Rect2(at + Vector2(7, -5), Vector2(2, 8)), INK)
	overlay.draw_rect(Rect2(at + Vector2(4, -2), Vector2(8, 2)), INK)

func draw(overlay: Control) -> void:
	for card: Dictionary in records:
		var rect: Rect2 = card.rect
		var origin := rect.position
		var accent: Color = card.accent
		var y := 16 if not card.compact else 0
		_badge._plate(overlay, rect, Color("#163345"), GOLD, overlay.map_view.hovered_province == card.province)
		_flag(overlay, origin + Vector2(7, 12 if card.compact else 20), accent)
		if not card.compact:
			overlay.draw_string(_badge.face, origin + Vector2(27, 15), card.heading, HORIZONTAL_ALIGNMENT_LEFT, -1, 12, GOLD)
		overlay.draw_string(_badge.face, origin + Vector2(27, 17 + y), card.title, HORIZONTAL_ALIGNMENT_LEFT, -1, card.pixels, PAPER)
		var timer_box := Rect2(Vector2(rect.end.x - 6 - card.eta_width, origin.y + y + 3), Vector2(card.eta_width, 17))
		overlay.draw_rect(timer_box, INK)
		overlay.draw_string(_badge.face, timer_box.position + Vector2(0, 13), card.eta, HORIZONTAL_ALIGNMENT_CENTER, timer_box.size.x, 13, accent)
		var bar := Rect2(Vector2(origin.x + 6, rect.end.y - 6), Vector2(rect.size.x - 12, 3))
		overlay.draw_rect(bar, Color("#455563"))
		bar.size.x = roundf(bar.size.x * card.progress)
		if bar.has_area(): overlay.draw_rect(bar, accent)
