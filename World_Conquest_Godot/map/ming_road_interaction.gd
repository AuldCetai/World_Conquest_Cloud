extends RefCounted
## Interactive roads for the streamed Ming cells. Read the actual ribbon
## geometry only on a click or while marking improved roads. No global
## march-route index, ferry strokes, per-house nodes or map-wide pick scans.
var data
var _observer := ""
var _seen := false
var _levels := {}
var _development := {}

class Lines:
	var vertices := PackedVector2Array()
	var indices := PackedInt32Array()
	var routes: Array[PackedVector2Array] = []
	var boxes: Array[Rect2] = []
	var decks: Array[PackedVector2Array] = []
	var clipped := {}

	func prepare() -> void:
		if indices.is_empty(): return
		# ming_terrain_towns.ribbon joins consecutive stations with a fan
		# of quads. Five bands identify roads, six a bridge, two or three
		# the deck furniture. Ferry routes have no strip at all.
		var i := 0
		while i<indices.size():
			var first := indices[i]
			var count := indices[i+2]-first
			if count<2 or count>6: break
			var stride := (count-1)*6
			var end := first+count
			i+=stride
			while i<indices.size() and indices[i]==end and indices[i+2]-end==count:
				end+=count
				i+=stride
			if count==5:
				var path := PackedVector2Array()
				var box := Rect2()
				for j in range(first,end+1,count):
					var point := .5*(vertices[j]+vertices[j+count-1])
					box = Rect2(point,Vector2.ZERO) if path.is_empty() else box.expand(point)
					path.append(point)
				routes.append(path)
				boxes.append(box.grow(.001))
			elif count==6:
				var deck := PackedVector2Array()
				for j in range(first,end+1,count): deck.append(vertices[j])
				for j in range(end,first-1,-count): deck.append(vertices[j+count-1])
				decks.append(deck)
		vertices = PackedVector2Array()
		indices = PackedInt32Array()

	func pieces(id: String, data) -> Array:
		if clipped.has(id): return clipped[id]
		prepare()
		var result: Array[PackedVector2Array] = []
		var bounds: Rect2 = data.bounds[id]
		for i in routes.size():
			if not boxes[i].intersects(bounds): continue
			for ring: PackedVector2Array in data.outlines[id]:
				var strips := Geometry2D.intersect_polyline_with_polygon(routes[i],ring)
				if strips.is_empty(): continue
				for deck in decks:
					if not boxes[i].has_point(deck[0]) and not bounds.has_point(deck[0]): continue
					var rest: Array[PackedVector2Array] = []
					for strip in strips:
						rest.append_array(Geometry2D.clip_polyline_with_polygon(strip,deck))
					strips = rest
				result.append_array(strips)
		clipped[id]=result
		return result

func apply_snapshot(state: Dictionary, sight: bool) -> bool:
	if not _seen and not (state.has("visibility") or state.has("road_upgrades") or state.has("settlement_development")):
		return false
	var observer := str(state.get("player_tag",_observer))
	var reset := not _seen or observer!=_observer
	_observer=observer
	_seen=true
	if reset: _development={}
	if state.has("settlement_development"): _development=state.settlement_development
	if not reset and not state.has("road_upgrades"): return sight and not _levels.is_empty()
	var input: Dictionary=state.get("road_upgrades",{})
	var latest := {}
	for id: String in input:
		if data.provinces.get(id,{}).get("region_pack","")!="ming": continue
		var level := clampi(int(input[id]),0,2)
		if level>0: latest[id]=level
	var changed := latest!=_levels or (sight and not latest.is_empty())
	_levels=latest
	return changed

func _visible(id: String) -> bool:
	return data.road_settled(id) and (not _seen or int(data.visibility.get(id,0))==2)

func upgrade_level(id: String) -> int:
	return int(_levels.get(id,0)) if _visible(id) else 0

func paved(id: String) -> bool:
	if not _visible(id): return false
	if _seen: return upgrade_level(id)>0 or int(_development.get(id,0))>=6
	var dev: Dictionary=data.provinces.get(id,{}).get("development",{})
	return int(dev.get("Agriculture",0))+int(dev.get("Commerce",0))+int(dev.get("Infrastructure",0))>=6

func pick(point: Vector2, tolerance: float, cells: Dictionary, step: int, margin: int) -> String:
	var distance := tolerance*tolerance
	var answer := ""
	var pad := Vector2.ONE*(margin+tolerance+.001)
	var lo := Vector2i(((point-pad)/step).floor())
	var hi := Vector2i(((point+pad)/step).floor())
	for y in range(lo.y,hi.y+1):
		for x in range(lo.x,hi.x+1):
			var key := Vector2i(x,y)
			if not cells.has(key): continue
			var lines: Lines = cells[key][2]
			lines.prepare()
			for i in lines.routes.size():
				if not lines.boxes[i].grow(tolerance).has_point(point): continue
				var path := lines.routes[i]
				for j in range(1,path.size()):
					var q := Geometry2D.get_closest_point_to_segment(point,path[j-1],path[j])
					var d := point.distance_squared_to(q)
					if d>distance: continue
					var pid: String = data.pick(q,false)
					if data.provinces.get(pid,{}).get("region_pack","")=="ming" and _visible(pid):
						answer=pid
						distance=d
	return answer

func draw(target: Node2D, cells: Dictionary, step: int, margin: int) -> void:
	for id: String in _levels:
		var tier := upgrade_level(id)
		if tier==0 or not data.bounds.has(id): continue
		var area: Rect2 = data.bounds[id].grow(margin)
		var lo := Vector2i((area.position/step).floor())
		var hi := Vector2i((area.end/step).floor())
		for y in range(lo.y,hi.y+1):
			for x in range(lo.x,hi.x+1):
				var key := Vector2i(x,y)
				if not cells.has(key): continue
				var lines: Lines = cells[key][2]
				for path: PackedVector2Array in lines.pieces(id,data):
					if path.size()<2: continue
					var high := tier==2
					target.draw_polyline(path,Color("#6a4b29") if high else Color("#73543c"),.57 if high else .44,true)
					target.draw_polyline(path,Color("#ddba72") if high else Color("#b99367"),.45 if high else .33,true)
					target.draw_polyline(path,Color("#eadfc4") if high else Color("#cfc6ac"),.32 if high else .19,true)
