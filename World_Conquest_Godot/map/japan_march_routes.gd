extends RefCounted
## Ordered world-space road centrelines. The simulation owns the current leg
## and its dates. Only the displayed position is interpolated between ticks.
const FOLDER := "res://data/scenarios/japan_1400/"
const MAX_RETURN_ROUTES := 128
var _paths := {}
var _bypasses := {}
var _network: RoadNetwork
var _returns := {}
var _clock: Timer
var _day := -1
var _resume := 0.0
var _phase := 0.0
var _starts := {}
var _moving := false

func configure(data) -> void:
	_paths.clear()
	_bypasses.clear()
	_network = null
	_returns.clear()
	_starts.clear()
	_day = -1
	_resume = 0.0
	_phase = 0.0
	_moving = false
	if data.scenario.get("id") != "japan_1400":
		return
	var file := FileAccess.open(FOLDER + "march_routes.bin", FileAccess.READ)
	if file == null or file.get_buffer(4).get_string_from_ascii() != "JMR1" or file.get_buffer(64).get_string_from_ascii() != FileAccess.get_sha256(FOLDER + "roads.json"):
		push_error("Missing or stale Japanese march routes. Run tools/prepare_japan_marches.py.")
		return
	var count := file.get_32()
	for i in count:
		var key := file.get_pascal_string()
		var size := file.get_32()
		if size < 2 or file.get_position() + size * 8 > file.get_length():
			_paths.clear()
			push_error("Invalid march geometry for " + key)
			return
		var xy := file.get_buffer(size * 8).to_float32_array()
		var points := PackedVector2Array()
		points.resize(size)
		for j in size:
			points[j] = Vector2(xy[2*j], xy[2*j+1])
		_paths[key] = points
	# Modules are verified by MapData. The same cache and retreat search
	# handle both land roads and the unpainted portions of strait crossings.
	for region: Dictionary in data.modules:
		_bypasses.merge(region.get("retired_roads", {}))
		var routes: Dictionary = region.get("march_routes", {})
		for key: String in routes:
			var points := PackedVector2Array()
			for xy: Array in routes[key]:
				points.append(Vector2(xy[0], xy[1]))
			if points.size() >= 2 and not _paths.has(key):
				_paths[key] = points
		if region.id == "ming": preload("res://map/ming_road_alignment.gd").align_marches(region, _paths)

func enabled() -> bool:
	return not _paths.is_empty()

func between(a: String, b: String) -> PackedVector2Array:
	if a == b or _paths.is_empty():
		return PackedVector2Array()
	var key := a + "|" + b if a < b else b + "|" + a
	var points: PackedVector2Array
	if _paths.has(key):
		points = _paths[key]
	else:
		# A retreat to a distant capital can be a single timed leg. Join
		# existing roads for display only, always searching in the same direction.
		if not _returns.has(key):
			if _returns.size() >= MAX_RETURN_ROUTES:
				_returns.erase(_returns.keys()[0])
			if _bypasses.has(key):
				# Old saves can contain a timed march on a retired road.
				# Keep these display-only joins out of the routing graph.
				var via: String = _bypasses[key]
				var joined := between(key.get_slice("|",0), via)
				joined.append_array(between(via, key.get_slice("|",1)).slice(1))
				_returns[key] = joined
			else:
				if _network == null:
					_network = RoadNetwork.new(_paths)
				_returns[key] = _network.join_roads(key, _paths)
		points = _returns[key]
	# Callers can reverse a result in place without modifying a cached road.
	points = points.duplicate()
	if a > b:
		points.reverse()
	return points

class RoadNetwork extends AStar2D:
	var ids := {}
	var towns := PackedStringArray()
	var lengths: Array[Dictionary] = []

	func _init(paths: Dictionary) -> void:
		for key: String in paths:
			var line: PackedVector2Array = paths[key]
			var start := _town(key.get_slice("|", 0), line[0])
			var end := _town(key.get_slice("|", 1), line[-1])
			var length := 0.0
			for i in range(1, line.size()):
				length += line[i-1].distance_to(line[i])
			lengths[start][end] = length
			lengths[end][start] = length
			connect_points(start, end)

	func _town(town: String, pos: Vector2) -> int:
		if not ids.has(town):
			ids[town] = towns.size()
			add_point(towns.size(), pos)
			towns.append(town)
			lengths.append({})
		return ids[town]

	func _compute_cost(from_id: int, to_id: int) -> float:
		return lengths[from_id][to_id]

	func join_roads(key: String, paths: Dictionary) -> PackedVector2Array:
		var a := key.get_slice("|", 0)
		var b := key.get_slice("|", 1)
		var result := PackedVector2Array()
		if not ids.has(a) or not ids.has(b):
			return result
		var chain := get_id_path(ids[a], ids[b])
		for i in range(1, chain.size()):
			var start := towns[chain[i-1]]
			var end := towns[chain[i]]
			var line: PackedVector2Array = paths[start + "|" + end if start < end else end + "|" + start]
			if start > end:
				line = line.duplicate()
				line.reverse()
			result.append_array(line if i == 1 else line.slice(1))
		return result

func sync_clock(timer: Timer, day: int, armies: Array) -> void:
	_clock = timer
	if day != _day:
		_day = day
		_resume = 0.0
		_phase = 0.0
		_starts.clear()
	_moving = false
	if not enabled():
		return
	if is_instance_valid(_clock) and not _clock.is_stopped():
		_phase = maxf(_phase, _elapsed())
	var current := {}
	for army: Dictionary in armies:
		var travel: Variant = army.get("travel")
		if not travel is Dictionary or travel.get("paused",false) or not travel.get("leg_days_remaining"):
			continue
		_moving = true
		var key := _leg_key(army, travel)
		# A fresh order issued partway through a day starts at the town.
		current[key] = _starts.get(key, _phase if float(travel.get("progress",0)) == 0.0 else 0.0)
	_starts = current

func _leg_key(army: Dictionary, travel: Dictionary) -> String:
	return str(army.get("id","")) + "|" + str(travel.get("source","")) + "|" + str(travel.get("target",""))

func restart_clock() -> void:
	_resume = _phase

func is_running() -> bool:
	return _moving and is_instance_valid(_clock) and not _clock.is_stopped()

func _elapsed() -> float:
	return lerpf(_resume, 1.0, clampf(1.0 - _clock.time_left / _clock.wait_time, 0.0, 1.0))

func advance() -> bool:
	if not is_running():
		return false
	var next := _elapsed()
	# Keep the position fixed on pause, speed changes or a pending native tick.
	if next <= _phase + .0001:
		return false
	_phase = next
	return true

func fraction(army: Dictionary, travel: Dictionary, progress: float) -> float:
	var days := float(travel.get("leg_days_remaining", 0.0))
	if days <= 0.0 or _phase <= 0.0:
		return progress
	var start := float(_starts.get(_leg_key(army, travel), 0.0))
	var elapsed := clampf((_phase - start) / maxf(.0001, 1.0 - start), 0.0, 1.0)
	return lerpf(progress, 1.0, elapsed / days)
