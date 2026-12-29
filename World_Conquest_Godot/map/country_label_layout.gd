extends RefCounted
## Port of Python renderer_next/country_labels.py: principal-axis interior
## chords, shallow curves, shrinking, padded glyph containment and two holdings.
## Godot polygon difference replaces Shapely covers; there is no Python runtime.
var font: Font
var geometry: Dictionary = {}
var bounds: Dictionary = {}
var advances: Dictionary = {}
var _lakes := {}

# Lake surfaces are independent artwork inside land provinces, not holes
# in the clickable polygons. Exclude only the surveyed lake triangles from
# name placement. The small index is shared by country and province text.
func index_lakes(data) -> void:
	_lakes.clear()
	if data.scenario.get("id","") != "japan_1400": return
	var sheet: Dictionary = data._read_json("res://data/scenarios/japan_1400/lake_beds.json")
	var tris: Array = sheet.get("triangles", [])
	var affected: Dictionary = sheet.get("minimap_paths", {})
	for i in range(0, tris.size() - 2, 3):
		var face := PackedVector2Array()
		for j in 3:
			face.append(Vector2(tris[i+j][0], tris[i+j][1]))
		var box := Rect2(face[0], Vector2.ZERO).expand(face[1]).expand(face[2])
		for id: String in affected:
			if not data.bounds.has(id) or not box.intersects(data.bounds[id], true): continue
			if not _lakes.has(id): _lakes[id] = []
			_lakes[id].append([box, face])

func advance(character: String) -> float:
	if not advances.has(character):
		advances[character] = maxf(.15, font.get_string_size(character, HORIZONTAL_ALIGNMENT_LEFT, -1, 48).x / 48.0)
	return advances[character]

static func area(ring: PackedVector2Array) -> float:
	var result := 0.0
	for i in ring.size(): result += ring[i].cross(ring[(i + 1) % ring.size()])
	return absf(result) * .5

func covered(quad: PackedVector2Array, ids: Array) -> bool:
	# Subtract all actual owned polygons from the padded glyph. Unlike point
	# sampling, this rejects concavities, holes, foreign strips and narrow cuts.
	var fragments: Array = [quad]
	var box := Rect2(quad[0], Vector2.ZERO)
	for point: Vector2 in quad: box = box.expand(point)
	for id: String in ids:
		if not box.intersects(bounds[id], true): continue
		if _lakes.has(id):
			for lake: Array in _lakes[id]:
				if box.intersects(lake[0]) and not Geometry2D.intersect_polygons(quad, lake[1]).is_empty():
					return false
		for ring: PackedVector2Array in geometry[id]:
			var remaining: Array = []
			for fragment: PackedVector2Array in fragments:
				for piece: PackedVector2Array in Geometry2D.clip_polygons(fragment, ring):
					if area(piece) > .00001: remaining.append(piece)
			fragments = remaining
			if fragments.is_empty(): return true
	return false

func chords(origin: Vector2, axis: Vector2, ids: Array) -> Array:
	var intervals: Array = []
	var normal_weights := axis.orthogonal().abs()
	for id: String in ids:
		var box: Rect2 = bounds[id]
		# A line outside the province bounds cannot cross any of its rings.
		# Allow for rounding in the float coordinates at the box edges.
		var half_span := (box.size * .5).dot(normal_weights)
		var tolerance := .000001 * (box.position.abs() + box.size + origin.abs()).dot(normal_weights) + .00001
		if absf(axis.cross(box.get_center() - origin)) > half_span + tolerance:
			continue
		for ring: PackedVector2Array in geometry[id]:
			if ring.is_empty(): continue
			var hits: Array[float] = []
			var a := ring[0] - origin
			var ay := axis.cross(a)
			for i in range(1, ring.size() + 1):
				var b := ring[i % ring.size()] - origin
				var by := axis.cross(b)
				if (ay > 0) != (by > 0): hits.append(axis.dot(a.lerp(b, ay / (ay - by))))
				a = b
				ay = by
			hits.sort()
			for i in range(0, hits.size() - 1, 2): intervals.append(Vector2(hits[i], hits[i + 1]))
	intervals.sort_custom(func(a, b): return a.x < b.x)
	var merged: Array = []
	for interval: Vector2 in intervals:
		if not merged.is_empty() and interval.x <= merged[-1].y + .0001:
			merged[-1].y = maxf(merged[-1].y, interval.y)
		else: merged.append(interval)
	merged.sort_custom(func(a, b): return a.y - a.x > b.y - b.x)
	return merged.slice(0, 2)

func principal(ids: Array) -> Dictionary:
	var points := PackedVector2Array()
	var extent: Rect2 = bounds[ids[0]]
	for id: String in ids:
		extent = extent.merge(bounds[id])
		for ring: PackedVector2Array in geometry[id]: points.append_array(ring)
	var hull := Geometry2D.convex_hull(points)
	var smallest := INF
	var theta := 0.0
	for i in range(hull.size() - 1):
		var axis := (hull[i + 1] - hull[i]).normalized()
		var normal := axis.orthogonal()
		var lo := Vector2(INF, INF)
		var hi := Vector2(-INF, -INF)
		for point: Vector2 in hull:
			var projection := Vector2(point.dot(axis), point.dot(normal))
			lo = lo.min(projection); hi = hi.max(projection)
		var size := hi - lo
		if size.x * size.y < smallest:
			smallest = size.x * size.y
			theta = axis.angle() + (PI / 2.0 if size.y > size.x else 0.0)
	while theta > PI / 2: theta -= PI
	while theta < -PI / 2: theta += PI
	# Representative interior point: midpoint of the widest horizontal chord
	# through an owned polygon's bounding centre, rather than a bounding centroid.
	var center := extent.get_center()
	var best := 0.0
	for id: String in ids:
		for interval: Vector2 in chords(bounds[id].get_center(), Vector2.RIGHT, [id]):
			if interval.y - interval.x > best:
				best = interval.y - interval.x
				center = bounds[id].get_center() + Vector2((interval.x + interval.y) * .5, 0)
	return {"theta": theta, "center": center, "radius": extent.size.length()}

func layout(text: String, ids: Array, limit := 8.0) -> Dictionary:
	var width := 0.0
	for character: String in text: width += advance(character)
	if width <= 0 or ids.is_empty(): return {}
	var frame := principal(ids)
	var angles: Array = [frame.theta, 0.0] if absf(frame.theta) < 1.1 else [0.0, frame.theta]
	var best: Dictionary = {}
	var score := 0.0
	for angle: float in angles:
		var axis := Vector2.from_angle(angle)
		var normal := Vector2(-axis.y, axis.x)
		for offset: float in [0.0, -.12, .12, -.24, .24]:
			var origin: Vector2 = frame.center + normal * frame.radius * offset
			for interval: Vector2 in chords(origin, axis, ids):
				var anchor := origin + axis * (interval.x + interval.y) * .5
				var base := minf(limit, (interval.y - interval.x) * .82 / (width + 1))
				for shrink: float in [1.0, .8, .6, .4]:
					var pixels := base * shrink
					if pixels < 1 or pixels * (1 - absf(angle) * .08) <= score: continue
					for curve: float in [.06, -.06, .025, -.025, 0.0]:
						var glyphs: Array = []
						var span := width * pixels
						var cursor := -span / 2.0
						var fits := true
						var extent := Rect2(anchor, Vector2.ZERO)
						for character: String in text:
							var step := advance(character) * pixels
							var x := cursor + step / 2.0
							cursor += step
							var y := curve * span * (1 - pow(2 * x / span, 2))
							var rotation := angle + atan2(-8 * curve * x / span, 1)
							var position := anchor + axis * x + normal * y
							var half := Vector2((advance(character) + .28) * pixels / 2, .76 * pixels)
							var quad := PackedVector2Array()
							for corner: Vector2 in [Vector2(-1, -1), Vector2(1, -1), Vector2(1, 1), Vector2(-1, 1)]:
								var point := position + (corner * half).rotated(rotation)
								quad.append(point); extent = extent.expand(point)
							if not covered(quad, ids): fits = false; break
							if character != " ": glyphs.append({"text": character, "offset": position - anchor, "angle": rotation,
								"quad": quad, "baseline": Vector2(-advance(character) * 24, font.get_ascent(48) * .5)})
						if fits and not glyphs.is_empty():
							best = {"text": text, "position": anchor, "pixels": 48, "font_scale": pixels / 48,
								"glyphs": glyphs, "bounds": extent, "world_scaled": true, "minimum_zoom": 7.0 / pixels}
							score = pixels * (1 - absf(angle) * .08)
							break
	return best
