extends SceneTree
## Headless probe for the retained glyphs on the Japan + Korea campaign map.
const ROOT := "res://data/scenarios/japan_1400/"
const Overlay = preload("res://map/overlay_layer.gd")
const MapData = preload("res://map/map_data.gd")

class Camera extends Control:
	var center := Vector2.ZERO
	var zoom := 16.0
	func world_to_screen(point: Vector2) -> Vector2:
		return (point - center) * zoom + size / 2
	func screen_to_world(point: Vector2) -> Vector2:
		return (point - size / 2) / zoom + center

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var data := MapData.new()
	if not data.load_files(ROOT + "campaign.json", ROOT + "polygons.json", false):
		printerr(data.errors)
		quit(1)
		return
	var overlay := Overlay.new()
	var camera := Camera.new()
	overlay.data = data
	overlay.map_view = camera
	camera.size = Vector2(1400, 900)
	overlay.size = camera.size
	overlay.country_layout.geometry = overlay._label_rings
	overlay.country_layout.bounds = data.bounds
	var labels = overlay.static_labels
	await labels.build(overlay)
	var records: Array = labels.provinces + labels.areas
	var glyph_count := 0
	var korean_count := 0
	var valid: bool = not labels.provinces.is_empty() and not labels.areas.is_empty()
	var originals: Array = []
	for record: Dictionary in records:
		if data.provinces[record.ids[0]].get("region_pack") == "korea":
			korean_count += 1
		var glyphs: Array = labels.curved_glyphs(record.text, record.height, record.ascent)
		originals.append(glyphs)
		var metrics: PackedFloat64Array = record.glyphs
		if metrics.size() != glyphs.size() * 4:
			valid = false
			break
		for i in glyphs.size():
			var glyph: Dictionary = glyphs[i]
			var offset := i * 4
			valid = valid and glyph.character == record.text[i] \
				and glyph.point == Vector2(metrics[offset], metrics[offset + 1]) \
				and glyph.angle == metrics[offset + 2] and glyph.advance == metrics[offset + 3]
		glyph_count += glyphs.size()
	for id: String in data.province_ids:
		data.visibility[id] = 2
	for mode: String in ["Provinces", "Areas"]:
		overlay.label_mode = mode
		var names: Array = labels.provinces if mode == "Provinces" else labels.areas
		for index in [0, names.size() - 1]:
			if names.is_empty(): break
			var sample: Dictionary = names[index]
			camera.center = sample.point
			valid = valid and sample in labels.visible_records(overlay, names)
			data.visibility[sample.ids[0]] = 0
			valid = valid and sample not in labels.visible_records(overlay, names)
			data.visibility[sample.ids[0]] = 2
	# Compare the two allocations by releasing only the glyphs in this fixture.
	var before := OS.get_static_memory_usage()
	originals.clear()
	var after := OS.get_static_memory_usage()
	for record: Dictionary in records:
		record.glyphs = null
	var packed_bytes := after - OS.get_static_memory_usage()
	valid = valid and korean_count > 0 and labels.builds == 1 and glyph_count > 0
	print("Compact labels valid=", valid, " records=", records.size(), " Korea=", korean_count,
		" glyphs=", glyph_count, " dictionary_bytes~", before - after, " packed_bytes~", packed_bytes)
	overlay.free()
	camera.free()
	quit(0 if valid else 1)
