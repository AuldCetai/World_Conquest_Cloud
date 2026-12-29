extends Node2D
## Independent, screen-sized capital emblems above terrain and settlements.
var data
var map_view: Control
var seats := PackedStringArray()
var drawn_capitals := PackedStringArray()
var _star := PackedVector2Array()
var _ordered := PackedStringArray()
var _layout := PackedStringArray()
var _opacity := PackedFloat32Array()
var _layout_zoom := -1.0
var _regional := false
var revision := 0

func configure(view: Control, catalog) -> void:
	map_view = view
	data = catalog
	_regional = data.scenario.get("id", "") == "japan_1400"
	_star.clear()
	for i in 10:
		_star.append(Vector2.from_angle(-PI / 2 + i * PI / 5) * (4.8 if i % 2 == 0 else 2.2))
	# Topmost within the map overlay, below sibling management sidebars.
	z_index = 0
	rebuild()

func rebuild() -> void:
	var previous := seats.duplicate()
	seats.clear()
	_layout_zoom = -1.0
	for tag: String in data.countries:
		var capital := str(data.countries[tag].get("capital", ""))
		if data.centers.has(capital) and data.owner(capital) == tag and not data.is_water(capital):
			seats.append(capital)
	if previous != seats: revision += 1
	queue_redraw()

# Reserve seats in world space so the same symbols remain visible as the
# camera pans. Hidden capitals never participate, even as spacing obstacles.
func _arrange(home: String, zoom: float) -> void:
	var visible_seats := PackedStringArray()
	for id: String in seats:
		if int(data.visibility.get(id, 0)) >= 2: visible_seats.append(id)
	var order := PackedStringArray()
	if home in visible_seats: order.append(home)
	for tag in ["JMNG", "JASH", "JJOS", "VDAI"]:
		var seat := str(data.countries.get(tag, {}).get("capital", ""))
		if seat in visible_seats and not seat in order: order.append(seat)
	var principal := order.duplicate()
	var priority := principal.size()
	for id: String in visible_seats:
		if id not in principal: order.append(id)
	if zoom == _layout_zoom and order == _ordered: return
	_layout_zoom = zoom
	_ordered = order
	_layout.clear()
	_opacity.clear()
	var spacing := lerpf(28.0, 13.5, smoothstep(0.06, 0.9, zoom))
	var placed := PackedVector2Array()
	for i in order.size():
		var id := order[i]
		var point: Vector2 = data.centers[id]
		var gap := 13.5 if i < priority else spacing
		var distance_sq := pow((gap + 5.0) / zoom, 2)
		for previous: Vector2 in placed:
			distance_sq = minf(distance_sq, previous.distance_squared_to(point))
		var opacity := smoothstep(gap, gap + 5.0, sqrt(distance_sq) * zoom)
		if opacity < 0.01: continue
		placed.append(point)
		_layout.append(id)
		_opacity.append(opacity)

# Other markers can reserve the same anchors before this child draws.
func active_seats() -> PackedStringArray:
	if not _regional or map_view.zoom >= 1.65: return seats
	_arrange(str(data.countries.get(map_view.player_tag, {}).get("capital", "")), map_view.zoom)
	return _layout

func _draw() -> void:
	drawn_capitals.clear()
	if data == null or (_regional and map_view.borders_only): return
	var zoom: float = map_view.zoom
	var home := str(data.countries.get(map_view.player_tag, {}).get("capital", "")) if _regional else ""
	var broad := _regional and zoom < 1.65
	var ids := active_seats()
	var viewport := Rect2(Vector2.ZERO, map_view.size).grow(10)
	var scale_factor := lerpf(0.65, 1.0, smoothstep(0.06, 0.90, zoom)) if broad else 1.0
	for i in ids.size():
		var id := ids[i]
		if not broad and int(data.visibility.get(id, 0)) < 2: continue
		var point: Vector2 = data.centers[id] * zoom + map_view.offset
		if not viewport.has_point(point): continue
		drawn_capitals.append(id)
		var primary := id == home
		var opacity := _opacity[i] if broad else 1.0
		draw_set_transform(point, 0.0, Vector2.ONE * (1.0 if primary else scale_factor))
		if primary:
			draw_circle(Vector2.ZERO, 7.5, Color("#241f1a"), true, -1, true)
			draw_circle(Vector2.ZERO, 6.7, Color("#f6c867"), true, -1, true)
		draw_circle(Vector2.ZERO, 5.5, Color(Color("#302315"), opacity), true, -1, true)
		draw_colored_polygon(_star, Color(Color("#ffe18a"), opacity))
	draw_set_transform(Vector2.ZERO)
