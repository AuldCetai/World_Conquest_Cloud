extends Node2D
## Independent, screen-sized capital emblems above terrain and settlements.
var data
var map_view: Control
var seats := PackedStringArray()
var drawn_capitals := PackedStringArray()
func configure(view: Control, catalog) -> void:
	map_view = view
	data = catalog
	# Topmost within the map overlay, below sibling management sidebars.
	z_index = 0
	rebuild()
func rebuild() -> void:
	seats.clear()
	for tag: String in data.countries:
		var capital := str(data.countries[tag].get("capital", ""))
		if data.centers.has(capital) and data.owner(capital) == tag and not data.is_water(capital):
			seats.append(capital)
	queue_redraw()
func _draw() -> void:
	drawn_capitals.clear()
	if data == null: return
	for id: String in seats:
		if int(data.visibility.get(id, 0)) < 2: continue
		var point: Vector2 = data.centers[id] * map_view.zoom + map_view.offset
		if not Rect2(Vector2.ZERO, map_view.size).grow(10).has_point(point): continue
		drawn_capitals.append(id)
		draw_circle(point, 5.5, Color("#302315"), true, -1, true)
		var star := PackedVector2Array()
		for i in 10:
			star.append(point + Vector2.from_angle(-PI / 2 + i * PI / 5) * (4.8 if i % 2 == 0 else 2.2))
		draw_colored_polygon(star, Color("#ffe18a"))
