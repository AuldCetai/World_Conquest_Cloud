extends Control
## A bounded political raster, not a second map renderer. Geometry strings are
## cached per campaign; ownership/fog changes coalesce into one texture upload.
## Camera changes only move the viewport rectangle and never rebuild the image.
var map_view: Control
var _data: RefCounted
var _paths: Dictionary = {}
var _coverage: Dictionary[String, Rect2i] = {}
var _lake_paths: Dictionary = {}
# Keep the static coastline cached even when sight and ownership change.
var _uncharted: Image
var compass := preload("res://ui/sea_compass.gd").new()
var _world_rect := Rect2()
var _map_to_raster := Vector2.ONE
var _draw_order: Array[String] = []
const CELL := 12
var _cell_order := {}
var _raster_size := Vector2i(384, 192)
var _texture: ImageTexture
var _raster: Image
var _dirty := Rect2i()
var _pending := false
var _dragging := false
var raster_builds := 0
var partial_builds := 0
var geometry_builds := 0
var last_build_ms := 0.0
var geometry_build_ms := 0.0
var first_build_ms := 0.0
var texture_bytes := 0
var _border: StyleBoxFlat

func _ready() -> void:
	mouse_filter = Control.MOUSE_FILTER_STOP
	tooltip_text = "World overview — click or drag to move the camera. Unknown territory remains hidden."
	resized.connect(queue_redraw)
	add_child(compass)
	compass.setup(self)
	get_window().focus_exited.connect(_cancel_drag)

func bind_map(view: Control) -> void:
	if is_instance_valid(map_view):
		map_view.view_changed.disconnect(_camera_changed)
		map_view.presentation_changed.disconnect(refresh)
		map_view.ownership_patched.disconnect(_ownership_patched)
		map_view.scenario_loaded.disconnect(_scenario_changed)
	_cancel_drag()
	map_view = view
	_data = null
	_texture = null
	_raster = null
	_paths.clear()
	map_view.view_changed.connect(_camera_changed)
	map_view.presentation_changed.connect(refresh)
	map_view.ownership_patched.connect(_ownership_patched)
	map_view.scenario_loaded.connect(_scenario_changed)
	refresh()

func _scenario_changed(_count: int) -> void:
	refresh()

func _camera_changed(_zoom: float, _offset: Vector2) -> void:
	queue_redraw()

func refresh() -> void:
	# An empty pending rectangle always means a full refresh. In particular
	# a visibility change must supersede any queued ownership changes.
	_dirty = Rect2i()
	_queue_rebuild()

func _ownership_patched(ids: PackedStringArray) -> void:
	if ids.is_empty() or (_pending and not _dirty.has_area()): return
	if _raster == null or _data != map_view.data or ids.size() > 64:
		refresh()
		return
	var frame := Rect2i(Vector2i.ZERO, _raster_size)
	for id: String in ids:
		if not _coverage.has(id):
			refresh()
			return
		var region := _coverage[id].intersection(frame)
		if not region.has_area(): continue
		_dirty = _dirty.merge(region) if _dirty.has_area() else region
	if _dirty.get_area() * 3 > frame.get_area():
		refresh()
	elif _dirty.has_area():
		_queue_rebuild()

func _queue_rebuild() -> void:
	if _pending: return
	_pending = true
	_rebuild.call_deferred()

func _path(points: Variant, precise: bool, subdivisions := 1) -> String:
	var result := PackedStringArray()
	var step := _map_to_raster*subdivisions
	var previous := Vector2i(-2147483647, -2147483647)
	var count: int = points.size() / 2 if precise else points.size()
	for index in count:
		var point := Vector2(points[index * 2], points[index * 2 + 1]) if precise else Vector2(points[index])
		var pixel := Vector2i(((point - _world_rect.position) * step).round())
		if pixel == previous: continue
		previous = pixel
		result.append("%d,%d" % [pixel.x, pixel.y])
	if result.size() < 3: return ""
	return "M" + "L".join(result) + "Z"

func _rebuild() -> void:
	_pending = false
	var patch := _dirty
	_dirty = Rect2i()
	if not is_instance_valid(map_view) or map_view.data == null: return
	var started := Time.get_ticks_usec()
	var data = map_view.data
	var new_geometry: bool = _data != data
	if new_geometry:
		patch = Rect2i()
		_raster = null
		_data = data
		_paths.clear()
		_coverage.clear()
		geometry_builds += 1
		_world_rect = data.world_rect
		var regional: bool = data.scenario.get("id","") == "japan_1400" and int(data.scenario.get("ocean_expansion_version",0)) == 1
		compass.configure(_world_rect,regional)
		# Use more of the 384×192 pixel budget on height for the Pacific chart.
		var limit := Vector2i(256,280) if _world_rect.size.aspect()<1.0 else Vector2i(384,192)
		var fit := minf(limit.x / _world_rect.size.x, limit.y / _world_rect.size.y)
		_raster_size = Vector2i((_world_rect.size * fit).ceil()).clamp(Vector2i.ONE, limit)
		_map_to_raster = Vector2(_raster_size) / _world_rect.size
		_draw_order.clear()
		var land: Array[String] = []
		var expanded: bool = data.scenario.has("region_modules")
		_lake_paths = {}
		if data.scenario.get("id") == "japan_1400":
			_lake_paths = data._read_json("res://data/scenarios/japan_1400/lake_beds.json").get("minimap_paths", {})
		for id: String in data.province_ids:
			var parts := PackedStringArray()
			var precise: bool = data.precise_outlines.has(id)
			for ring: Variant in data.precise_outlines.get(id, []) if precise else data.outlines.get(id, []):
				parts.append(_path(ring, precise))
			_paths[id] = "".join(parts)
			if not data.bounds.has(id):
				# Legacy editor geometry can contain a province with no rings.
				continue
			var bounds: Rect2 = data.bounds[id]
			var start := Vector2i(((bounds.position - _world_rect.position) * _map_to_raster).floor())
			var end := Vector2i(((bounds.end - _world_rect.position) * _map_to_raster).ceil())
			# Include the rounded outline and antialiasing fringe.
			_coverage[id] = Rect2i(start, end - start).grow(2)
			if expanded and not data.is_water(id):
				# Draw the islands over the sea. Keep tiny islands navigable even
				# when rounding has collapsed the outline to a single pixel.
				land.append(id)
				if _paths[id].is_empty() or (bounds.size * _map_to_raster).length() < 1.5:
					var dot := (Vector2(data.centers[id]) - _world_rect.position) * _map_to_raster
					_coverage[id] = Rect2i(Vector2i(dot.floor()), Vector2i.ONE).grow(2)
					_paths[id] = "M%.2f,%.2fh1.6v1.6h-1.6Z" % [dot.x - .8, dot.y - .8]
			else:
				_draw_order.append(id)
		_draw_order.append_array(land)
		_cell_order.clear()
		var frame := Rect2i(Vector2i.ZERO, _raster_size)
		for index in _draw_order.size():
			var cover := _coverage[_draw_order[index]].intersection(frame)
			if not cover.has_area(): continue
			for y in range(cover.position.y / CELL, (cover.end.y - 1) / CELL + 1):
				for x in range(cover.position.x / CELL, (cover.end.x - 1) / CELL + 1):
					var cell := Vector2i(x,y)
					if not _cell_order.has(cell): _cell_order[cell] = []
					_cell_order[cell].append(index)
		_uncharted = null
		if data.get("uncharted_rings") != null:
			# Retain subpixel Pacific islands in the mask without a larger texture.
			var subdivisions := 4 if compass.visible else 1
			var unknown := PackedStringArray()
			for ring: PackedVector2Array in data.uncharted_rings:
				# Once surveyed, land is painted by the province raster above.
				if data.scenario.has("southern_expansion_version") and not ring.is_empty() and ring[0].y < 15771.: continue
				unknown.append(_path(ring,false,subdivisions))
			if not unknown.is_empty():
				var mask := Image.new()
				var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d"><path d="%s" fill="#030507" fill-rule="evenodd"/></svg>' % [_raster_size.x,_raster_size.y,_raster_size.x*subdivisions,_raster_size.y*subdivisions,"".join(unknown)]
				if mask.load_svg_from_string(svg) == OK:
					_uncharted = mask
				else: push_error("Could not rasterize chart coastline.")
	if new_geometry: geometry_build_ms = float(Time.get_ticks_usec() - started) / 1000.0
	var image := _rasterize_overview(data, patch)
	if image.is_empty():
		_raster = null
		return
	if patch.has_area():
		_raster.blit_rect(image, patch, patch.position)
		partial_builds += 1
	else:
		_raster = image
	if _texture != null and _texture.get_size() == Vector2(_raster.get_size()): _texture.update(_raster)
	else: _texture = ImageTexture.create_from_image(_raster)
	raster_builds += 1
	texture_bytes = image.get_data_size()
	last_build_ms = float(Time.get_ticks_usec() - started) / 1000.0
	if new_geometry: first_build_ms = last_build_ms
	queue_redraw()

func _patch_order(patch: Rect2i) -> Array[String]:
	# Keep exact paint order across cell boundaries and overlapping islands.
	var found := {}
	for y in range(patch.position.y / CELL, (patch.end.y - 1) / CELL + 1):
		for x in range(patch.position.x / CELL, (patch.end.x - 1) / CELL + 1):
			for index: int in _cell_order.get(Vector2i(x,y), []): found[index] = true
	var indices := found.keys()
	indices.sort()
	var result: Array[String] = []
	for index: int in indices:
		var id := _draw_order[index]
		if _coverage[id].intersects(patch): result.append(id)
	return result

func _rasterize_overview(data, patch := Rect2i()) -> Image:
	# Preserve the SVG coordinate system and original paint order, including
	# coast overlaps, islands, lakes and terra incognita above the provinces.
	var partial := patch.has_area()
	var svg := PackedStringArray(['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d"><rect width="100%%" height="100%%" fill="#08131a"/>' % [_raster_size.x, _raster_size.y]])
	for id: String in _patch_order(patch) if partial else _draw_order:
		var visibility := int(data.visibility.get(id, 0))
		if visibility == 0 or _paths[id].is_empty(): continue
		var color: Color = Color("#245066") if data.is_water(id) else data.country_color(data.owner(id))
		if visibility == 1: color = color.darkened(.45)
		svg.append('<path d="%s" fill="#%s" fill-rule="evenodd"/>' % [_paths[id], color.to_html(false)])
	if not _lake_paths.is_empty():
		var origin := -_world_rect.position * _map_to_raster
		svg.append('<g transform="matrix(%.8f 0 0 %.8f %.8f %.8f)">' % [_map_to_raster.x, _map_to_raster.y, origin.x, origin.y])
		for id: String in _lake_paths:
			var visibility := int(data.visibility.get(id, 0))
			if visibility == 0: continue
			var water := Color("#245066")
			if visibility == 1: water = water.darkened(.45)
			svg.append('<path d="%s" fill="#%s" fill-rule="evenodd"/>' % [_lake_paths[id], water.to_html(false)])
		svg.append("</g>")
	svg.append("</svg>")
	var image := Image.new()
	if image.load_svg_from_string("".join(svg)) != OK:
		push_error("Could not rasterize minimap overview.")
	elif _uncharted != null:
		var region := patch if partial else Rect2i(Vector2i.ZERO,_raster_size)
		image.blend_rect(_uncharted,region,region.position)
	return image

func overview_rect() -> Rect2:
	if _data == null: return Rect2()
	var available := (size - Vector2(12, 12)).max(Vector2.ONE)
	var scale_value: float = minf(available.x / _world_rect.size.x, available.y / _world_rect.size.y)
	var extent: Vector2 = _world_rect.size * scale_value
	return Rect2((size - extent) * .5, extent)

func camera_rect() -> Rect2:
	if _data == null: return Rect2()
	var rect := overview_rect()
	var area: Rect2 = map_view.visible_map_rect() if compass.visible else Rect2(Vector2.ZERO,map_view.size)
	var world_rect := Rect2(map_view.screen_to_world(area.position), area.size / map_view.zoom)
	world_rect = world_rect.intersection(_world_rect)
	if not world_rect.has_area(): return Rect2()
	var scale_value := rect.size / _world_rect.size
	return Rect2(rect.position + (world_rect.position - _world_rect.position) * scale_value, world_rect.size * scale_value)

func _draw() -> void:
	draw_style_box(_frame(), Rect2(Vector2.ZERO, size))
	if _texture == null: return
	draw_texture_rect(_texture, overview_rect(), false)
	var camera := camera_rect()
	if camera.has_area():
		draw_rect(camera, Color(1, .9, .55, .12), true)
		draw_rect(camera, Color("#fff0b0"), false, 1.5)
		if compass.visible and camera.size.length() < 7:
			_pin(camera.get_center(),Color("#ffdd92"))
	var target: Vector2 = compass.point_on_chart()
	if target.is_finite():
		var rect := overview_rect()
		_pin(rect.position + (target-_world_rect.position) / _world_rect.size * rect.size, Color("#97f4ef"))

func _pin(point: Vector2, hue: Color) -> void:
	draw_circle(point,5,Color("#091319"),false,3,true)
	draw_circle(point,5,hue,false,1.3,true)

func _cancel_drag() -> void:
	_dragging = false
	compass.dismiss()

func _get_tooltip(at: Vector2) -> String:
	if not compass.visible or not overview_rect().has_point(at): return tooltip_text
	return "%s\nClick or drag to pan. Double-click to zoom in." % compass.coordinates(_destination(at))

func _frame() -> StyleBoxFlat:
	if _border != null: return _border
	var box := StyleBoxFlat.new()
	box.bg_color = Color("#0d1b24")
	box.border_color = Color("#d9ad62")
	box.set_border_width_all(2)
	_border = box
	return box

func _destination(point: Vector2) -> Vector2:
	var rect := overview_rect()
	var fraction := ((point-rect.position)/rect.size).clamp(Vector2.ZERO,Vector2.ONE)
	return _world_rect.position + fraction*_world_rect.size

func navigate(point: Vector2, magnify := false) -> void:
	if _data == null: return
	var target := _destination(point)
	if compass.visible:
		# Centre inside uncovered space even when a management panel is open.
		var next := maxf(map_view.zoom*2.0,.48) if magnify else -1.0
		map_view.focus_position(target,next)
	else:
		map_view.offset = map_view.size / 2.0 - target * map_view.zoom
		map_view._fitted = false
		map_view._apply_camera()
	map_view.grab_focus()

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.button_index == MOUSE_BUTTON_LEFT:
		_dragging = event.pressed
		if _dragging: navigate(event.position,event.double_click)
		accept_event()
	elif event is InputEventMouseMotion and _dragging:
		navigate(event.position)
		accept_event()
