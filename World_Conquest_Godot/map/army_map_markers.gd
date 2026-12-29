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
		overlay.player_tag, overlay.show_armies, closeup, overlay.show_capitals,
		overlay.capital_emblems.revision if overlay.capital_emblems != null else 0]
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
	if _badge == null: _badge = JapanBadge.new()
	var lanes: Dictionary = {}
	for army: Dictionary in overlay.armies:
		var province := str(army.get("province", army.get("location", "")))
		if not overlay.data.centers.has(province) or int(overlay.data.visibility.get(province, 0)) < 2: continue
		if str(army.get("status", "")) in ["disbanded", "merged", "retired", "destroyed"]: continue
		var owner := str(army.get("owner", "Neutral"))
		# At the regional scale retain own armies, threats and battles.
		# Background scouts must not carpet the narrow island chains.
		if view.zoom < 1.20 and overlay.data.countries.has("JMNG") and owner != overlay.player_tag:
			if not army.get("selected",false) and not army.get("hostile",false) and army.get("status","") != "engaged":
				if view.zoom < .56 or not army.get("friendly",false): continue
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
	# A regiment follows the road junction. The capital emblem sits on
	# the legal centre, which can be several houses away from that road.
	if overlay.show_capitals and overlay.capital_emblems != null and overlay.marches.enabled():
		for id: String in overlay.capital_emblems.active_seats():
			if int(overlay.data.visibility.get(id, 0)) < 2: continue
			var seat: Vector2 = overlay._point(id)
			if not protected_cities.has(id) or seat.distance_squared_to(overlay.army_location(id)) > 1.0:
				_reserved_towns.append(seat)
	_placement_order.assign(records)
	for record: Dictionary in records:
		var detailed: bool = record.friendly or bool(record.army.get("known_strength", false))
		if not detailed and not record.selected: record.eta_text = ""
		var caption := "??"
		if detailed:
			var men := maxi(0,roundi(record.army.get("men",0)))
			caption = str(men) if men < 1000 else ("%d,%03d" % [floori(men/1000.),men%1000])
			if not closeup and men >= 10000: caption = "%.1fk" % (men/1000.)
			if not record.army.has("men"): caption = str(record.army.get("label","??"))
		record["own"] = record.owner == overlay.player_tag
		record["caption"] = caption
		record["detailed"] = detailed
		var scale: float = clampf(pow(maxf(.01, view.zoom), .08), 1.0, 1.2)
		record["scale"] = scale
		var font_size := 18 if closeup else roundi(15.0 * scale)
		record["font_size"] = font_size
		record["closeup"] = closeup
		var widths := _badge.dimensions(caption,record.eta_text,font_size)
		var body_size := Vector2(widths.x,34. if closeup else roundf(28.0*scale))
		var eta_width := widths.y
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
			record.eta_rect = Rect2(rect.position+Vector2(body_size.x+4.,2.),Vector2(eta_width,body_size.y-4.))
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
	if record.own: return Color("#75ecc2")
	if record.friendly: return Color("#82c5ff")
	return Color("#ff8974") if record.hostile else Color("#d2b37e")

func _draw_route(overlay: Control, record: Dictionary) -> void:
	var points: PackedVector2Array = record.route_points
	if points.size() < 2: return
	var bounds := Rect2(points[0], Vector2.ZERO)
	for point: Vector2 in points: bounds = bounds.expand(point)
	# A perfectly horizontal/vertical route still has a visible stroke.
	if not Rect2(Vector2.ZERO, overlay.size).grow(20).intersects(bounds.grow(5)): return
	var color := _color(record)
	if bool(record.travel.get("returning", false)): color = Color("#9cbddc")
	var size := 1.15 if record.selected else .88
	overlay.draw_polyline(points, Color(.025, .04, .05, .9), 9.0*size, true)
	overlay.draw_polyline(points, color.darkened(.15), 6.5*size, true)
	overlay.draw_polyline(points, Color("#142634"), 4.0*size, true)
	var completed: PackedVector2Array = record.progress_points
	if completed.size() > 1: overlay.draw_polyline(completed, color.lightened(.26), 3.6*size, true)
	var heading := Vector2.ZERO
	var completed_length := 0.
	for i in range(1,completed.size()):
		var delta := completed[i]-completed[i-1]
		if delta.length_squared()>.00001: heading = delta.normalized()
		completed_length += delta.length()
	if heading.is_zero_approx(): heading = points[0].direction_to(points[1])
	# Studs are spaced on the remaining road rather than per sampled point.
	# Clip the search to this viewport even on a transcontinental march.
	if record.selected:
		var travelled := 0.
		var viewport := Rect2(Vector2.ZERO,overlay.size).grow(10.)
		for i in range(1,points.size()):
			var a := points[i-1]
			var b := points[i]
			var length := a.distance_to(b)
			if viewport.intersects(Rect2(a,Vector2.ZERO).expand(b).grow(2.)):
				var towards := a.direction_to(b)
				var side := towards.orthogonal()*3.
				var next := maxf(0.,ceilf((travelled-51.)/86.))*86.+51.
				while next<travelled+length:
					if next>completed_length+17.:
						var tip := a+towards*(next-travelled)
						if viewport.has_point(tip) and tip.distance_squared_to(points[-1])>484.:
							var back := tip-towards*4.
							overlay.draw_polyline(PackedVector2Array([back+side,tip,back-side]),Color("#ffe6a3"),1.8,true)
					next += 86.
			travelled += length
	var direction := (points[-1] - points[-2]).normalized()
	var normal := direction.orthogonal()
	var end := points[-1]
	for pass_id in 2:
		var tip := end-direction*pass_id*2.
		var heel := end-direction*(15.-pass_id*2.)
		var span := normal*(9.-pass_id*2.)
		overlay.draw_colored_polygon(PackedVector2Array([tip,heel+span,heel+direction*3.,heel-span]), Color("#101a21") if pass_id==0 else color)
	var center: Vector2 = record.anchor
	overlay.draw_circle(center,9.5*size,Color("#08141f"),true,-1,true)
	overlay.draw_circle(center,8.*size,Color("#ffdd84") if record.selected else color,true,-1,true)
	overlay.draw_circle(center,6.6*size,Color("#122831"),true,-1,true)
	var axis := heading*size
	overlay.draw_colored_polygon(PackedVector2Array([center+axis*5.7,center-axis*3.8+axis.orthogonal()*4.1,center-axis*1.6,center-axis*3.8-axis.orthogonal()*4.1]),color.lightened(.32))

func _draw_leader(overlay: Control, record: Dictionary) -> void:
	var rect: Rect2 = record.body_rect
	if record.anchor.distance_to(rect.get_center()) > rect.size.y * .6:
		var closest := Vector2(clampf(record.anchor.x, rect.position.x, rect.end.x), clampf(record.anchor.y, rect.position.y, rect.end.y))
		var direction: Vector2 = closest - record.anchor
		var start: Vector2 = record.anchor + direction.normalized() * minf(11 if not record.route_points.is_empty() else 6, direction.length())
		overlay.draw_line(start, closest, Color("#12232c"), 3, true)
		overlay.draw_line(start, closest, _color(record), 1, true)
		if record.route_points.is_empty() and direction.length()>10.:
			overlay.draw_circle(start,3.8,Color("#0a141b"),true,-1,true)
			overlay.draw_circle(start,2.4,Color("#ffdf88") if record.selected else _color(record),true,-1,true)

func _draw_card(overlay: Control, record: Dictionary) -> void:
	_badge.paint(overlay,record,_color(record))
	_draw_general_stars(overlay,record.body_rect,int(record.army.get("general_stars",0)),record.scale)


func _draw_general_stars(overlay: Control, rect: Rect2, count: int, scale: float) -> void:
	count = clampi(count, 0, 3)
	if count == 0: return
	var radius := 4.4 * scale
	var center_x := roundf(rect.get_center().x)
	var w := radius*count*1.24 + 3.
	var at := Vector2(center_x,roundf(rect.position.y)-1.)
	var band := PackedVector2Array([at+Vector2(-w-3,0),at+Vector2(-w,-12),at+Vector2(w,-12),at+Vector2(w+3,0)])
	overlay.draw_colored_polygon(band,Color("#101b20"))
	overlay.draw_polyline(band,Color("#cba05e"),1.,true)
	for index in count:
		var center := at+Vector2((float(index)-float(count-1)/2.)*radius*2.35,-5.7)
		var points := PackedVector2Array()
		for vertex in 10:
			var angle := -PI / 2.0 + float(vertex) * TAU / 10.0
			points.append(center + Vector2(cos(angle), sin(angle)) * radius * (1.0 if vertex % 2 == 0 else .44))
		overlay.draw_colored_polygon(points, Color("#ffda76"))

func draw_battle(overlay: Control, battle: Dictionary) -> void:
	if _badge == null: _badge = JapanBadge.new()
	var rect: Rect2 = battle.rect
	rect.position = rect.position.round()
	var trim := Color("#b7ad92") if battle.resolved else Color("#ffbb68")
	var count := mini(3,battle.flags.size())
	var at := rect.get_center()
	var pin := at+Vector2(0,rect.size.y*.5)
	overlay.draw_colored_polygon(PackedVector2Array([pin+Vector2(-6,0),pin+Vector2(0,7),pin+Vector2(6,0)]),trim)
	_badge._plate(overlay,rect,Color("#323b40") if battle.resolved else Color("#5e1c23"),trim,false)
	# The public list contains participating flags, without side assignments.
	var width := 17. if count==3 else 24.
	for i in count:
		var flag: Texture2D = overlay.data.flag(str(battle.flags[i]))
		var left := rect.position.x + (4.+19.*i if count==3 else 4.+52.*i)
		var cloth := Rect2(Vector2(left,at.y-roundf(width/3.)),Vector2(width,roundf(width/3.)*2.))
		overlay.draw_rect(cloth.grow(1.),Color("#120f12"))
		if flag != null: overlay.draw_texture_rect(flag,cloth,false)
		else: overlay.draw_rect(cloth,overlay.data.country_color(str(battle.flags[i])))
	_draw_swords(overlay,at+Vector2(28. if count==3 else 0.,0),battle.resolved)

func _draw_swords(overlay: Control, point: Vector2, resolved := false) -> void:
	overlay.draw_circle(point, 13, Color("#170e10"),true,-1,true)
	overlay.draw_circle(point, 11, Color("#46433f") if resolved else Color("#8a272a"),true,-1,true)
	overlay.draw_arc(point, 11.5, 0, TAU, 28, Color("#b7ad92") if resolved else Color("#ffc476"), 1.5, true)
	for sign_value in [-1, 1]:
		var a := point + Vector2(-6 * sign_value, -7)
		var b := point + Vector2(6 * sign_value, 7)
		overlay.draw_line(a, b, Color("#654820"), 4.4, true)
		overlay.draw_line(a, b, Color("#ffe5a0"), 2.3, true)
		var normal := (b - a).normalized().orthogonal()
		var guard := a.lerp(b, .78)
		overlay.draw_line(guard - normal * 3.5, guard + normal * 3.5, Color("#e2b765"), 2.1, true)
