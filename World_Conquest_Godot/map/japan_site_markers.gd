extends RefCounted
## Screen-space helpers for construction and training. The caller supplies
## the visible town anchors only. Work never scales with untouched provinces.
const INK := Color("#091c27")

static func obstacles(overlay: Control, anchors: Dictionary) -> Array[Rect2]:
	var map = overlay.map_view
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
	return reserved

static func place(anchor: Vector2, dimensions: Vector2, bounds: Rect2, reserved: Array[Rect2], rings: int) -> Rect2:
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

static func draw_leaders(overlay: Control, records: Array[Dictionary]) -> void:
	for card: Dictionary in records:
		var anchor: Vector2 = card.anchor
		var end := anchor.clamp(card.rect.position, card.rect.end)
		var start := anchor.move_toward(end, 7)
		overlay.draw_line(start, end, INK, 3.5, true)
		overlay.draw_line(start, end, card.accent, 1.5, true)
		overlay.draw_circle(start, 3.4, INK, true, -1, true)
		overlay.draw_circle(start, 2.2, card.accent, true, -1, true)
