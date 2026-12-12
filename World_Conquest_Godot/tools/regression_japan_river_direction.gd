extends SceneTree
## Measures advection on real Japanese channels at four compass bearings and a
## tributary/receiving pair. Also reads the retained GPU mesh on every reach.
const Landscape = preload("res://map/landscape_layer.gd")
const MapData = preload("res://map/map_data.gd")
const RIVERS := "res://data/scenarios/japan_1400/rivers.json"
const ZOOM := 16.
const CENTER := Vector2(128, 128)
var failures: Array[String] = []
var river_file := RIVERS

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--rivers="): river_file = arg.trim_prefix("--rivers=")
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if not ok:
		failures.append(message)
		printerr("FAIL ", message)

func point(value: Array) -> Vector2:
	return Vector2(float(value[0]), float(value[1]))

func make_layer(rows: Array) -> Node2D:
	var layer := Landscape.new()
	layer.data = MapData.new()
	layer._configure_rivers({"schema":1,"rivers":rows})
	return layer

func nearest_station(row: Dictionary, junction: Vector2) -> Vector2:
	var pts: Array = row.points
	var along := float(row.flow_station_at_source)
	var nearest := Vector2(INF, 0)
	for i in range(1,pts.size()):
		var a := point(pts[i-1])
		var b := point(pts[i])
		var closest := Geometry2D.get_closest_point_to_segment(junction,a,b)
		var d := closest.distance_to(junction)
		if d<nearest.x: nearest = Vector2(d,along+a.distance_to(closest))
		along += a.distance_to(b)
	return nearest

func inspect_mesh(rows: Array) -> void:
	var layer := make_layer(rows)
	var water := layer.get_node("RiverWater") as MeshInstance2D
	var arrays := water.mesh.surface_get_arrays(0)
	var vertices: PackedVector2Array = arrays[Mesh.ARRAY_VERTEX]
	var uvs: PackedVector2Array = arrays[Mesh.ARRAY_TEX_UV]
	var samples := {}
	for i in range(vertices.size()-1):
		# Two opposing strip vertices represent the actual channel centreline.
		if uvs[i].x != -1. or uvs[i+1].x != 1. or uvs[i].y != uvs[i+1].y: continue
		var grid := Vector2i(((vertices[i]+vertices[i+1])*.5*128.).round())
		if not samples.has(grid): samples[grid] = []
		samples[grid].append(uvs[i].y)
	var missing := 0
	var station_count := 0
	var continuing := 0
	var at_sea := 0
	var lake_sources := 0
	var by_id := {}
	var largest_seam := 0.
	for row: Dictionary in rows: by_id[row.id] = row
	for row: Dictionary in rows:
		var positions: Array = row.points
		var current: Vector2 = point(positions[0])
		var longitudinal: float = row.flow_station_at_source
		for i in positions.size():
			var next_point := point(positions[i])
			longitudinal += current.distance_to(next_point)
			current = next_point
			var grid := Vector2i((current*128.).round())
			var match_found := false
			# The GPU stores map positions and interpolation as float32.
			for dx in range(-1,2):
				for dy in range(-1,2):
					for station: float in samples.get(grid+Vector2i(dx,dy),[]):
						if absf(station-longitudinal) < .008: match_found = true
			if not match_found: missing += 1
			station_count += 1
		if row.get("parent_id"):
			var receiving := nearest_station(by_id[row.parent_id],current)
			largest_seam = maxf(largest_seam,absf(longitudinal-receiving.y))
			check(receiving.x<.025 and absf(longitudinal-receiving.y)<.008,
					"joining strips share one physical point and wave station at "+str(row.id))
			continuing += 1
		if row.get("start_lake"): lake_sources += 1
		if not row.get("parent_id") and not row.get("end_lake"):
			check(absf(longitudinal)<.008,"rendered station at sea is zero on "+str(row.id))
			at_sea += 1
	check(missing==0, "%d of %d real vertices lack the baked flow coordinate" % [missing,station_count])
	check(continuing>0 and at_sea>0,"real tributaries and coastal outlets present")
	check(layer.get_child_count()==2 and layer.river_mesh_builds==1,"full river network uses two static meshes")
	print("Verified real mesh stations=",station_count," sea reaches=",at_sea," joining reaches=",continuing,
			" lake outlet reaches=",lake_sources," largest junction station error=",largest_seam)
	layer.free()

func strongest_segment(row: Dictionary, bucket := -1, near := Vector2.INF) -> Dictionary:
	var choice := {}
	var best := -1.
	var pts: Array = row.points
	var width := float(row.width_map_units)
	for i in range(1,pts.size()):
		var a := point(pts[i-1])
		var b := point(pts[i])
		var tangent := a.direction_to(b)
		var heading := posmod(roundi(tangent.angle()/(PI*.5)),4)
		if bucket>=0 and heading!=bucket: continue
		var length := a.distance_to(b)
		# Surveyed outlets have short, closely spaced vertices. At zoom 16 a
		# 2.4-unit segment still has 38 pixels available for a 4–8px shift.
		if length < 2.4 or (i == 1 and not row.get("start_lake")): continue
		var score := minf(18.,length)*minf(2.6,width)
		var midpoint := a.lerp(b, .5)
		if near.is_finite():
			score /= 1. + midpoint.distance_to(near) * .045
		if score>best:
			best=score
			choice={"row":row,"center":midpoint,"tangent":tangent,"score":score,
					"radius":mini(94,int(length*ZOOM*.31)),"half_width":clampi(int(width*ZOOM*.12),1,3)}
	return choice

func pick_sites(rows: Array) -> Array:
	var choices: Array = []
	for b in 4:
		var best := {}
		for row: Dictionary in rows:
			var candidate := strongest_segment(row,b)
			if candidate.get("score",-1.)>best.get("score",-1.): best=candidate
		check(not best.is_empty(),"compass direction %d represented" % b)
		if not best.is_empty():
			best.label="bearing-%d"%b
			choices.append(best)
	var by_id := {}
	for row: Dictionary in rows: by_id[row.id]=row
	var best_pair: Array=[]
	var best_score := -1.
	var lake_sites: Array[Dictionary] = []
	for row: Dictionary in rows:
		var parent: Variant=row.get("parent_id")
		if parent and by_id.has(parent):
			var junction := point(row.points[-1])
			var child := strongest_segment(row, -1, junction)
			var receiving := strongest_segment(by_id[parent], -1, junction)
			var score := minf(child.get("score",-1.),receiving.get("score",-1.))
			if score > best_score:
				best_score = score
				best_pair = [child, receiving]
		if row.get("start_lake"):
			var candidate := strongest_segment(row, -1, point(row.points[0]))
			check(not candidate.is_empty(), "measurable outlet reach for " + str(row.start_lake))
			if not candidate.is_empty():
				candidate.label = str(row.start_lake) + " discharge"
				lake_sites.append(candidate)
	check(best_pair.size()==2,"tributary/receiving channel pair represented")
	if best_pair.size()==2:
		best_pair[0].label = "tributary"
		best_pair[1].label = "receiving channel"
		choices.append_array(best_pair)
	choices.append_array(lake_sites)
	return choices

func add_view(site: Dictionary) -> void:
	var view := SubViewport.new()
	view.size=Vector2i(256,256)
	view.render_target_update_mode=SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	var backdrop := ColorRect.new()
	backdrop.color=Color("#99a379")
	backdrop.size=Vector2(view.size)
	view.add_child(backdrop)
	var layer := make_layer([site.row])
	layer.scale=Vector2.ONE*ZOOM
	layer.position=CENTER-Vector2(site.center)*ZOOM
	view.add_child(layer)
	site.view=view

func sample_frames(sites: Array) -> Array:
	await process_frame
	await RenderingServer.frame_post_draw
	var frames := []
	for site: Dictionary in sites: frames.append(site.view.get_texture().get_image())
	return frames

func temporal_error(a: Image,b: Image,c: Image, site: Dictionary, shift: int) -> float:
	var error := 0.
	var t: Vector2=site.tangent
	for s in range(-site.radius,site.radius+1):
		for h in range(-site.half_width,site.half_width+1):
			var at := CENTER + t*s + t.orthogonal()*h
			var p := Vector2i(at.round())
			var q := Vector2i((at+t*shift).round())
			var old_delta := b.get_pixelv(p).g-a.get_pixelv(p).g
			var new_delta := c.get_pixelv(q).g-b.get_pixelv(q).g
			error += (old_delta-new_delta)*(old_delta-new_delta)
	return error

func run() -> void:
	if DisplayServer.get_name()=="headless":
		printerr("Requires an OpenGL rendering device")
		quit(2)
		return
	var rows: Array=JSON.parse_string(FileAccess.get_file_as_string(river_file)).rivers
	inspect_mesh(rows)
	var sites := pick_sites(rows)
	for site: Dictionary in sites: add_view(site)
	var a := await sample_frames(sites)
	await create_timer(.78).timeout
	var b := await sample_frames(sites)
	await create_timer(.78).timeout
	var c := await sample_frames(sites)
	for i in sites.size():
		var site: Dictionary = sites[i]
		var ahead := INF
		var back := INF
		var best_step := 0
		for shift in range(2,15):
			var e := temporal_error(a[i],b[i],c[i],site,shift)
			if e < ahead:
				ahead = e
				best_step = shift
			back=minf(back,temporal_error(a[i],b[i],c[i],site,-shift))
		check(ahead<back*.90 and ahead<temporal_error(a[i],b[i],c[i],site,0),
				"pattern must move downstream on %s (%s)" % [site.row.id,site.label])
		print(site.label," · ",site.row.id, " direction=",site.tangent," downstream shift=",best_step," forward/reverse error=",[ahead,back])
	print("PASS real river network flow" if failures.is_empty() else str(failures))
	quit(0 if failures.is_empty() else 1)
