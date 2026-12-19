extends RefCounted
## Tactical presentation of observer-filtered army.travel records. No movement
## timing, combat prediction or hidden-world inference belongs in this renderer.
const Closeup = preload("res://map/japan_closeup.gd")
const JapanBadge = preload("res://map/japan_army_badge.gd")
var _badge: JapanBadge
# A draw over open water can leave the entire tactical layout pending.
# Pick/inspection tools still get the full layout, including distant records.
var _dormant: Control
var _empty_view := Rect2()
var _empty_zoom := 0.0
var records: Array[Dictionary] = []:
	get:
		if is_instance_valid(_dormant): build(_dormant)
		return records
var forecasts: Array[Dictionary] = []:
	get:
		if is_instance_valid(_dormant): build(_dormant)
		return forecasts
var _signature: Array = []
var _hits: Array = []

# All obstacle tests are local in screen space. A strip may contain the same
# blocker as its neighbour, so a candidate must still test exact overlap.
const STRIP := 96.0
# Only snapshots and zoom changes affect lanes, labels, and route geometry.
# Placement is in stable ID order. Painting and picking share selection order.
var _placement_order: Array[Dictionary] = []
var _expected := {}
var _reserved_towns := PackedVector2Array()
var _prepared_offset := Vector2.ZERO
var _source_offset := Vector2.ZERO
var _last_offset := Vector2.ZERO
var _march_dirty := false
var _pan_limit := 0.0
# Leave space for the label search (16 rings), the badge and its ETA.
const MARCH_MARGIN := 1024.0
var _march_in_view := false
var _cards: Array[Dictionary] = []
var _swords: Array[Dictionary] = []

func invalidate() -> void:
	_empty_view = Rect2()
	_signature.clear()

func advance_march() -> bool:
	_march_dirty = needs_march_frame()
	return _march_dirty

func needs_march_frame() -> bool:
	return _march_in_view or (_signature.is_empty() and _dormant == null)

func _track_march(leg: PackedVector2Array, viewport: Vector2) -> void:
	# A bend can enter the view even with both endpoints far away. Only
	# the current leg changes between days. Future legs are static.
	if _march_in_view or leg.is_empty(): return
	var box := Rect2(leg[0], Vector2.ZERO)
	for point in leg: box = box.expand(point)
	var gap := (box.position - viewport).max(-box.end)
	var room := maxf(gap.x, gap.y) - MARCH_MARGIN
	if room <= 0.0:
		_march_in_view = true
	else:
		# Force a rebuild before panning into a dormant leg, even if the
		# timer has since been paused. Its phase still advances off screen.
		_pan_limit = minf(_pan_limit, room)

# Only the draw pass may defer work. The projected envelope includes the
# full 16-ring label search, ETA, leader and sword. Check every road bend,
# even when both endpoint towns are far away from the camera.
func defer_empty_draw(overlay: Control) -> bool:
	var view: Control = overlay.map_view
	if not overlay.show_armies or not overlay.marches.enabled() or view.zoom < 7.5:
		return false
	var area := Rect2(-view.offset, overlay.size)
	if _empty_zoom == view.zoom and _empty_view.encloses(area): return true
	# A nearby layout is already cheap to translate. Retry the broad phase
	# when the next army update arrives or when leaving the last empty view.
	if not _signature.is_empty(): return false
	var padded := area.grow(256.0)
	var check := Rect2(padded.position + view.offset, padded.size).grow(1280.0)
	var world := Rect2((check.position - view.offset) / view.zoom, check.size / view.zoom)
	for army: Dictionary in overlay.armies:
		var id := str(army.get("province", army.get("location", "")))
		if not overlay.data.centers.has(id): continue
		if check.has_point(overlay._point(id)) or check.has_point(overlay.army_location(id)): return false
		var travel: Variant = army.get("travel")
		if not travel is Dictionary or travel.is_empty(): continue
		var friendly: bool = army.get("owner") == overlay.player_tag or army.get("friendly", false)
		var ids := _known_route(overlay, travel, friendly)
		for town in ids:
			if check.has_point(overlay._point(town)): return false
		for i in range(1, ids.size()):
			var leg: PackedVector2Array = overlay.marches.between(ids[i-1], ids[i])
			if leg.is_empty():
				# A curved fallback can bend by 14 px plus its lane offset.
				var a: Vector2 = overlay.army_location(ids[i-1])
				var b: Vector2 = overlay.army_location(ids[i])
				if check.intersects(Rect2(a, Vector2.ZERO).expand(b).grow(14.0 + 3.0 * overlay.armies.size())): return false
			else:
				var bounds := Rect2(leg[0], Vector2.ZERO)
				for point in leg: bounds = bounds.expand(point)
				if world.intersects(bounds, true): return false
	_empty_zoom = view.zoom
	_empty_view = padded
	_dormant = overlay
	_march_in_view = false
	_hits = []
	return true

func build(overlay: Control) -> void:
	_dormant = null
	_empty_view = Rect2()
	if overlay.data == null or overlay.map_view == null:
		records.clear(); _placement_order.clear(); forecasts.clear(); _signature.clear(); _hits = []; return
	var view: Control = overlay.map_view
	var closeup: bool = Closeup.enabled and view.zoom >= 7.5 and overlay.marches.enabled()
	var next: Array = [overlay.data.get_instance_id(), view.zoom, overlay.size,
		overlay.player_tag, overlay.show_armies, closeup]
	if next != _signature:
		_signature = next
		_prepare(overlay, view, closeup)
	elif not _march_dirty:
		if view.offset == _last_offset: return
		# Translate existing placements up to the nearest clamping edge.
		var shift: Vector2 = view.offset - _source_offset
		if maxf(absf(shift.x), absf(shift.y)) < _pan_limit:
			_last_offset = view.offset
			_translate(shift, overlay.size)
			return
	_march_dirty = false
	_last_offset = view.offset
	_layout(overlay)

func _prepare(overlay: Control, view: Control, closeup: bool) -> void:
	records.clear()
	_expected.clear()
	_placement_order.clear()
	_reserved_towns.clear()
	_prepared_offset = view.offset
	if not overlay.show_armies: return
	if closeup and _badge == null: _badge = JapanBadge.new()
	var lanes: Dictionary = {}
	for army: Dictionary in overlay.armies:
		var province := str(army.get("province", army.get("location", "")))
		if not overlay.data.centers.has(province) or int(overlay.data.visibility.get(province, 0)) < 2: continue
		if str(army.get("status", "")) in ["disbanded", "merged", "retired", "destroyed"]: continue
		var owner := str(army.get("owner", "Neutral"))
		if view.zoom < .56 and overlay.data.countries.has("JMNG") and owner != overlay.player_tag:
			if not army.get("selected",false) and not army.get("hostile",false) and army.get("status","") != "engaged": continue
		var friendly: bool = owner == overlay.player_tag or bool(army.get("friendly", false))
		var travel: Dictionary = army.get("travel", {}) if army.get("travel") is Dictionary else {}
		var route_ids := _known_route(overlay, travel, friendly)
		var leg_key := ""
		if route_ids.size() > 1:
			var pair := PackedStringArray([route_ids[0], route_ids[1]]); pair.sort(); leg_key = "|".join(pair)
		var record: Dictionary = {"id": str(army.get("id", "")), "owner": owner, "province": province,
			"selected": bool(army.get("selected", false)), "friendly": friendly, "hostile": bool(army.get("hostile", false)),
			"army": army, "travel": travel, "route_ids": route_ids, "leg_key": leg_key,
			"base_anchor": overlay._point(province) if army.get("status") == "engaged" else overlay.army_location(province), "progress": clampf(float(travel.get("progress", 0.0)), 0.0, 1.0),
			"route_points": PackedVector2Array(), "progress_points": PackedVector2Array(), "forecast_target": "",
			"eta_text": "", "eta_rect": Rect2()}
		records.append(record)
		if not leg_key.is_empty():
			if not lanes.has(leg_key): lanes[leg_key] = []
			lanes[leg_key].append(record)
	# Stable IDs keep coincident routes in the same lane after a daily snapshot.
	for group: Array in lanes.values():
		group.sort_custom(func(a: Dictionary, b: Dictionary): return a.id < b.id)
		for index in group.size(): group[index]["lane"] = (float(index) - float(group.size() - 1) / 2.0) * 6.0
	var protected_cities := {}
	records.sort_custom(func(a: Dictionary, b: Dictionary): return a.id < b.id)
	for record: Dictionary in records:
		var travel: Dictionary = record.travel
		var ids: Array[String] = record.route_ids
		if ids.size() > 1:
			var route := PackedVector2Array()
			var first_leg := PackedVector2Array()
			for index in range(ids.size() - 1):
				var a: Vector2 = overlay._point(ids[index]); var b: Vector2 = overlay._point(ids[index + 1])
				var lane: float = float(record.get("lane", 0.0)) if index == 0 else 0.0
				# Apply offset in a canonical direction even for opposing marches.
				if ids[index] > ids[index + 1]: lane = -lane
				var leg := PackedVector2Array()
				if overlay.marches.enabled():
					leg = overlay.marches.between(ids[index], ids[index + 1])
					if not leg.is_empty():
						leg = Transform2D(0.0, Vector2.ONE * view.zoom, 0.0, view.offset) * leg
					else:
						a = overlay.army_location(ids[index])
						b = overlay.army_location(ids[index+1])
				if leg.is_empty():
					leg = curved_leg(a, b, lane)
				if index == 0: first_leg = leg
				for point: Vector2 in leg:
					if route.is_empty() or point.distance_squared_to(route[-1]) > .0001: route.append(point)
			record["base_route"] = route
			record["first_leg"] = first_leg
			record["start_progress"] = record.progress
		if not travel.is_empty():
			if bool(travel.get("paused", false)):
				record.eta_text = "Paused"
			else:
				var remaining: Variant = travel.get("days_remaining")
				var estimated := bool(travel.get("eta_estimated", false))
				if not (remaining is int or remaining is float):
					remaining = travel.get("expected_battle_days_remaining")
					if not (remaining is int or remaining is float):
						remaining = travel.get("leg_days_remaining")
						estimated = false
				if remaining is int or remaining is float:
					record.eta_text = ("~" if estimated else "") + str(maxi(0, ceili(float(remaining)))) + "d"
			var target := str(travel.get("expected_battle_target", ""))
			if target in ids and travel.get("battle_forecast", "") == "expected" and overlay.data.centers.has(target) and int(overlay.data.visibility.get(target, 0)) == 2:
				record.forecast_target = target
				if not _expected.has(target): _expected[target] = []
				_expected[target].append(str(record.id))
		protected_cities[record.province] = true
		for id: String in ids: protected_cities[id] = true
	for id: String in protected_cities:
		_reserved_towns.append(overlay.army_location(id))
	_placement_order.assign(records)
	for record: Dictionary in records:
		var detailed: bool = record.friendly or bool(record.army.get("known_strength", false))
		var caption := "%0.1fk" % (float(record.army.get("men", 0.0)) / 1000.0) if detailed else "??"
		caption = str(record.army.get("label", caption)).replace(".", ",")
		record["caption"] = caption
		record["detailed"] = detailed
		var scale: float = clampf(pow(maxf(.01, view.zoom), .08), 1.0, 1.2)
		record["scale"] = scale
		var font_size := roundi(15.0 * scale)
		record["font_size"] = font_size
		record["closeup"] = closeup
		var body_size: Vector2
		var eta_width := 0.0
		if closeup:
			var widths := _badge.dimensions(caption, record.eta_text)
			body_size = Vector2(widths.x, JapanBadge.HEIGHT)
			eta_width = widths.y
		else:
			var text_width: float = clampf(overlay.font.get_string_size(caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size).x, 27.0 * scale, 74.0 * scale)
			body_size = Vector2(47.0 * scale + text_width, 28.0 * scale)
			if not str(record.eta_text).is_empty(): eta_width = overlay.font.get_string_size(record.eta_text, HORIZONTAL_ALIGNMENT_LEFT, -1, roundi(12.0 * scale)).x + 12.0 * scale
		var footprint := body_size + Vector2(eta_width + (4.0 if eta_width > 0 else 0.0), 0)
		record["body_size"] = body_size
		record["footprint"] = footprint
		record["eta_width"] = eta_width
	# Selected cards and routes win the final paint/hit order, without changing
	# layout or crowding when selection toggles.
	records.sort_custom(func(a: Dictionary, b: Dictionary): return not a.selected if a.selected != b.selected else a.id < b.id)

func _layout(overlay: Control) -> void:
	_cards.clear()
	_swords.clear()
	_hits = []
	forecasts.clear()
	_march_in_view = false
	_source_offset = overlay.map_view.offset
	var bounds: Rect2 = overlay.marker_bounds()
	_pan_limit = 1024.0 if bounds.has_area() else 0.0
	if not overlay.show_armies: return
	# Always project from the prepared snapshot, including after a long pan.
	var shift := _source_offset - _prepared_offset
	var transform := Transform2D(0.0, shift)
	var expected := _expected
	# Reserve actual positions and city anchors before placing any labels. The
	# march head and the settlement underneath remain visible even in a stack.
	var placed := {}
	for record: Dictionary in _placement_order:
		record.anchor = record.base_anchor + shift
		if record.has("first_leg"):
			var first_leg: PackedVector2Array = transform * record.first_leg
			record.route_points = transform * record.base_route
			record.progress = record.start_progress
			if overlay.marches.enabled() and record.travel.get("leg_days_remaining") != null and float(record.travel.leg_days_remaining) > 0.0:
				_track_march(first_leg, overlay.size)
				record.progress = overlay.marches.fraction(record.army, record.travel, record.start_progress)
			record.progress_points = prefix(first_leg, record.progress)
			if not record.progress_points.is_empty(): record.anchor = record.progress_points[-1]
		_reserve(placed, Rect2(record.anchor - Vector2.ONE * 8, Vector2.ONE * 16))
	for town in _reserved_towns:
		_reserve(placed, Rect2(town + shift - Vector2.ONE * 12, Vector2.ONE * 24))
	for tactical: Dictionary in overlay.tactical_records:
		var id := str(tactical.get("province", ""))
		if not overlay.data.centers.has(id) or int(overlay.data.visibility.get(id, 0)) < 2: continue
		var point: Vector2 = overlay._point(id)
		match str(tactical.get("kind", "")):
			"battle":
				_track_edge(Rect2(point + Vector2(-42, -53), Vector2(84, 26)), point, bounds.grow(-4))
				_reserve(placed, overlay.battle_card(point).grow_individual(2, 2, 2, 17))
			"fort": _reserve(placed, Rect2(point + Vector2(-23, -21), Vector2.ONE * 18))
			"siege": _reserve(placed, Rect2(point + Vector2(5, -21), Vector2.ONE * 18))
	# Forecasts get their own nearby space first, and are also painted last.
	for target: String in expected:
		var anchor: Vector2 = overlay._point(target)
		var rect := _place_forecast(anchor, bounds, placed)
		_reserve(placed, rect.grow(3))
		forecasts.append({"province": target, "position": rect.get_center(), "rect": rect, "army_ids": expected[target], "anchor": anchor})
	for record: Dictionary in _placement_order:
		var body_size: Vector2 = record.body_size
		var footprint: Vector2 = record.footprint
		var eta_width: float = record.eta_width
		var scale: float = record.scale
		var rect := _place_card(record.anchor, body_size, footprint, bounds, placed)
		_reserve(placed, rect.grow_individual(0, 16, 0, 0))
		record["body_rect"] = Rect2(rect.position, body_size)
		if eta_width > 0:
			record.eta_rect = Rect2(Vector2(rect.position.x + body_size.x + 4.0, rect.position.y + 3.0 * scale), Vector2(eta_width, 22.0 * scale))
		record["hit_rect"] = rect.grow(4.0)
		record["on_screen"] = Rect2(Vector2.ZERO, overlay.size).grow(40).intersects(rect)
	_update_hits()

func _update_hits() -> void:
	# Pointer motion and drawing share the same camera-specific hit list.
	for record: Dictionary in records:
		if record.on_screen: _hits.append({"rect": record.hit_rect, "body_rect": record.body_rect, "eta_rect": record.eta_rect, "id": record.id, "owner": record.owner, "anchor": record.anchor})

func _translate(shift: Vector2, viewport: Vector2) -> void:
	# Project from the original placement each time to avoid cumulative drift.
	if _cards.is_empty() and _swords.is_empty():
		for card in records: _cards.append(card.duplicate())
		for sword in forecasts: _swords.append(sword.duplicate())
	var transform := Transform2D(0.0, shift)
	var frame := Rect2(Vector2.ZERO, viewport).grow(40)
	for i in records.size():
		var card := records[i]
		var base := _cards[i]
		card.anchor = base.anchor + shift
		card.hit_rect = Rect2(base.hit_rect.position + shift, base.hit_rect.size)
		card.body_rect = Rect2(base.body_rect.position + shift, base.body_rect.size)
		if base.eta_rect.has_area(): card.eta_rect = Rect2(base.eta_rect.position + shift, base.eta_rect.size)
		if not base.route_points.is_empty():
			card.route_points = transform * base.route_points
			card.progress_points = transform * base.progress_points
		card.on_screen = frame.intersects(card.hit_rect.grow(-4.0))
	for i in forecasts.size():
		var base := _swords[i]
		forecasts[i].rect = Rect2(base.rect.position + shift, base.rect.size)
		forecasts[i].position = base.position + shift
		forecasts[i].anchor = base.anchor + shift
	_hits = []
	_update_hits()

func _track_edge(rect: Rect2, anchor: Vector2, bounds: Rect2) -> void:
	if _pan_limit <= 0.0: return
	if not bounds.has_point(anchor):
		# Off-screen labels are never clamped unless their anchor enters.
		var gap := (anchor - anchor.clamp(bounds.position, bounds.end)).abs()
		_pan_limit = minf(_pan_limit, maxf(gap.x, gap.y))
		return
	# Count rejected candidates too. A clamped one could change its collision.
	var margin := (rect.position.min(anchor) - bounds.position).min(bounds.end - rect.end.max(anchor))
	_pan_limit = minf(_pan_limit, minf(margin.x, margin.y) - 4.0)

func _clamp_label(rect: Rect2, anchor: Vector2, bounds: Rect2) -> Rect2:
	_track_edge(rect, anchor, bounds)
	# Do not pull labels of off-screen armies into the viewport.
	if bounds.has_point(anchor):
		var start := bounds.position + Vector2(4, 4)
		rect.position = rect.position.clamp(start, (bounds.end - rect.size - Vector2(4, 4)).max(start))
	return rect

func _reserve(placed: Dictionary, box: Rect2) -> void:
	var padded := box.grow(3)
	for row in range(floori(padded.position.y / STRIP), floori(padded.end.y / STRIP) + 1):
		if not placed.has(row): placed[row] = []
		placed[row].append(padded)

func _free(rect: Rect2, placed: Dictionary) -> bool:
	for row in range(floori(rect.position.y / STRIP), floori(rect.end.y / STRIP) + 1):
		if not placed.has(row): continue
		for other: Rect2 in placed[row]:
			if other.intersects(rect): return false
	return true

func _place_forecast(anchor: Vector2, bounds: Rect2, placed: Dictionary) -> Rect2:
	var rect := Rect2(anchor + Vector2(-12, -42), Vector2.ONE * 24)
	for ring in range(5):
		var distance := 30.0 + ring * 31.0
		for offset: Vector2 in [Vector2(0, -distance), Vector2(distance, 0), Vector2(0, distance), Vector2(-distance, 0)]:
			var candidate := _clamp_label(Rect2(anchor + offset - Vector2.ONE * 12, Vector2.ONE * 24), anchor, bounds)
			if _free(candidate, placed): return candidate
	return _clamp_label(rect, anchor, bounds)

func _place_card(anchor: Vector2, body_size: Vector2, footprint: Vector2, bounds: Rect2, placed: Dictionary) -> Rect2:
	var rect := Rect2(anchor + Vector2(-body_size.x / 2, -body_size.y - 17), footprint)
	for ring in range(16):
		var distance := 17.0 + ring * (body_size.y + 7)
		var offsets: Array[Vector2] = [Vector2(-body_size.x / 2, -body_size.y - distance), Vector2(-body_size.x / 2, distance), Vector2(distance, -body_size.y / 2), Vector2(-footprint.x - distance, -body_size.y / 2)]
		for offset: Vector2 in offsets:
			var candidate := _clamp_label(Rect2(anchor + offset - Vector2(0, 16), footprint + Vector2(0, 16)), anchor, bounds)
			if _free(candidate, placed):
				candidate.position.y += 16; candidate.size.y -= 16
				return candidate
	var fallback := _clamp_label(Rect2(rect.position - Vector2(0,16), rect.size + Vector2(0,16)), anchor, bounds)
	fallback.position.y += 16; fallback.size.y -= 16
	return fallback

func _known_route(overlay: Control, travel: Dictionary, friendly: bool) -> Array[String]:
	var result: Array[String] = []
	if travel.is_empty() or bool(travel.get("paused", false)): return result
	if bool(travel.get("route_cancelled", false)) and not bool(travel.get("returning", false)): return result
	var input: Array = travel.get("route", [])
	var limit := 2 if bool(travel.get("returning", false)) and bool(travel.get("route_cancelled", false)) else input.size()
	for value: Variant in input.slice(0, limit):
		var id := str(value)
		if not overlay.data.centers.has(id) or int(overlay.data.visibility.get(id, 0)) < (1 if friendly else 2): break
		if result.is_empty() or result[-1] != id: result.append(id)
	return result

static func curved_leg(a: Vector2, b: Vector2, lane := 0.0) -> PackedVector2Array:
	var delta := b - a
	if delta.length_squared() < .001: return PackedVector2Array([a])
	var normal := delta.normalized().orthogonal()
	var control := (a + b) * .5 + normal * (minf(14.0, delta.length() * .08) + lane * 2.0)
	var result := PackedVector2Array()
	var steps := clampi(ceili(delta.length() / 24.0), 4, 16)
	for index in range(steps + 1):
		var t := float(index) / steps
		result.append(a * (1-t) * (1-t) + control * 2.0 * (1-t) * t + b * t * t)
	return result

static func prefix(points: PackedVector2Array, progress: float) -> PackedVector2Array:
	if points.is_empty(): return PackedVector2Array()
	var total := 0.0
	for index in range(1, points.size()): total += points[index-1].distance_to(points[index])
	var remaining := total * clampf(progress, 0.0, 1.0)
	var result := PackedVector2Array([points[0]])
	for index in range(1, points.size()):
		var length := points[index-1].distance_to(points[index])
		if remaining <= length:
			result.append(points[index-1].lerp(points[index], remaining / maxf(.0001, length)))
			return result
		result.append(points[index]); remaining -= length
	return result

func hit_boxes() -> Array:
	return _hits

# Overlay already built this frame's layout before placing other labels.
func draw_prepared(overlay: Control) -> void:
	for record: Dictionary in records: _draw_route(overlay, record)
	# At board scale long leader lines must stay behind every nearby banner.
	for record: Dictionary in records:
		if record.on_screen: _draw_leader(overlay, record)
	for record: Dictionary in records:
		if record.on_screen: _draw_card(overlay, record)
	for record: Dictionary in forecasts:
		if overlay._on_screen(record.position, 30):
			var direction: Vector2 = record.position - record.anchor
			if direction.length() > 35:
				overlay.draw_line(record.anchor + direction.normalized() * 12, record.position - direction.normalized() * 12, Color("#d6b66f"), 1, true)
			_draw_swords(overlay, record.position)

func _color(record: Dictionary) -> Color:
	return Color("#9bd69e") if record.friendly else Color("#ef9481") if record.hostile else Color("#d9c38b")

func _draw_route(overlay: Control, record: Dictionary) -> void:
	var points: PackedVector2Array = record.route_points
	if points.size() < 2: return
	var bounds := Rect2(points[0], Vector2.ZERO)
	for point: Vector2 in points: bounds = bounds.expand(point)
	# A perfectly horizontal/vertical route still has a visible stroke.
	if not Rect2(Vector2.ZERO, overlay.size).grow(20).intersects(bounds.grow(5)): return
	var color := _color(record)
	if bool(record.travel.get("returning", false)): color = Color("#9cbddc")
	overlay.draw_polyline(points, Color(.025, .04, .05, .9), 9.0, true)
	overlay.draw_polyline(points, color.darkened(.15), 6.5, true)
	overlay.draw_polyline(points, Color("#23343c"), 4.0, true)
	var completed: PackedVector2Array = record.progress_points
	if completed.size() > 1: overlay.draw_polyline(completed, color.lightened(.18), 3.2, true)
	var direction := (points[-1] - points[-2]).normalized()
	var normal := direction.orthogonal()
	var end := points[-1]
	overlay.draw_colored_polygon(PackedVector2Array([end, end - direction * 11 + normal * 5, end - direction * 11 - normal * 5]), color)
	overlay.draw_circle(record.anchor, 4.0, Color("#17242b"))
	overlay.draw_circle(record.anchor, 2.3, color.lightened(.2))

func _draw_leader(overlay: Control, record: Dictionary) -> void:
	var rect: Rect2 = record.body_rect
	if record.anchor.distance_to(rect.get_center()) > rect.size.y * .6:
		var closest := Vector2(clampf(record.anchor.x, rect.position.x, rect.end.x), clampf(record.anchor.y, rect.position.y, rect.end.y))
		var direction: Vector2 = closest - record.anchor
		var start: Vector2 = record.anchor + direction.normalized() * minf(12, direction.length())
		overlay.draw_line(start, closest, Color("#12232c"), 3, true)
		overlay.draw_line(start, closest, _color(record), 1, true)

func _draw_card(overlay: Control, record: Dictionary) -> void:
	var rect: Rect2 = record.body_rect
	var scale: float = record.scale
	var color := _color(record)
	_draw_general_stars(overlay, rect, int(record.army.get("general_stars", 0)), scale)
	if record.closeup:
		_badge.paint(overlay, record, color)
		return
	overlay.draw_rect(rect.grow(1.5), Color(.015, .025, .03, .85))
	overlay.draw_rect(rect, Color("#142a29") if record.friendly else Color("#38252b") if record.hostile else Color("#1c2933"))
	overlay.draw_rect(rect, color.darkened(.15), false, 1.2)
	var flag: Texture2D = overlay.data.flag(record.owner)
	var flag_rect := Rect2(rect.position + Vector2(3, 4) * scale, Vector2(27, 19) * scale)
	if flag != null: overlay.draw_texture_rect(flag, flag_rect, false)
	else: overlay.draw_rect(flag_rect, overlay.data.country_color(record.owner))
	var label_center := rect.position + Vector2(34 * scale + (rect.size.x - 42 * scale) / 2.0, rect.size.y / 2.0)
	var font_size: int = record.font_size
	var text_size: Vector2 = overlay.font.get_string_size(record.caption, HORIZONTAL_ALIGNMENT_LEFT, -1, font_size)
	overlay.draw_string(overlay.font, label_center + Vector2(-text_size.x / 2.0, overlay.font.get_ascent(font_size) / 2.0 - 1), record.caption, HORIZONTAL_ALIGNMENT_LEFT, rect.size.x - 42 * scale, font_size, Color("#fff0cf"))
	var bar := Rect2(rect.end - Vector2(6 * scale, rect.size.y - 3 * scale), Vector2(3 * scale, rect.size.y - 6 * scale))
	overlay.draw_rect(bar, Color("#4a4b41"))
	if record.detailed:
		var morale := clampf(float(record.army.get("morale", 1.0)), 0, 1)
		var fill := Rect2(Vector2(bar.position.x, bar.end.y - bar.size.y * morale), Vector2(bar.size.x, bar.size.y * morale))
		overlay.draw_rect(fill, Color("#dd7966").lerp(Color("#9fd185"), morale))
	if record.selected: overlay.draw_rect(rect.grow(2.5), Color("#ffe19a"), false, 2.1)
	var eta: Rect2 = record.eta_rect
	if eta.has_area():
		overlay.draw_rect(eta, Color("#10202a")); overlay.draw_rect(eta, color.darkened(.2), false, 1)
		var pixels := roundi(12 * scale)
		var dimensions: Vector2 = overlay.font.get_string_size(record.eta_text, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels)
		overlay.draw_string(overlay.font, eta.get_center() + Vector2(-dimensions.x / 2, overlay.font.get_ascent(pixels) / 2 - 1), record.eta_text, HORIZONTAL_ALIGNMENT_LEFT, -1, pixels, Color("#f4e3ba"))


func _draw_general_stars(overlay: Control, rect: Rect2, count: int, scale: float) -> void:
	count = clampi(count, 0, 3)
	var radius := 5.0 * scale
	for index in count:
		var center := Vector2(rect.get_center().x + (float(index) - float(count - 1) / 2.0) * radius * 2.3, rect.position.y - radius - 2.0)
		var points := PackedVector2Array()
		for vertex in 10:
			var angle := -PI / 2.0 + float(vertex) * TAU / 10.0
			points.append(center + Vector2(cos(angle), sin(angle)) * radius * (1.0 if vertex % 2 == 0 else .44))
		overlay.draw_colored_polygon(points, Color("#f6ce55"))
		points.append(points[0])
		overlay.draw_polyline(points, Color("#654820"), 1.0, true)

func _draw_swords(overlay: Control, point: Vector2) -> void:
	overlay.draw_circle(point, 12, Color("#10212a"))
	overlay.draw_arc(point, 12, 0, TAU, 28, Color("#e8c67b"), 1.4, true)
	for sign_value in [-1, 1]:
		var a := point + Vector2(-6 * sign_value, -7)
		var b := point + Vector2(6 * sign_value, 7)
		overlay.draw_line(a, b, Color("#654820"), 4.4, true)
		overlay.draw_line(a, b, Color("#ffe5a0"), 2.3, true)
		var normal := (b - a).normalized().orthogonal()
		var guard := a.lerp(b, .78)
		overlay.draw_line(guard - normal * 3.5, guard + normal * 3.5, Color("#e2b765"), 2.1, true)
