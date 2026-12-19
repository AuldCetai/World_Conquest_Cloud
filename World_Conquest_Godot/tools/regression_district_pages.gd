extends SceneTree
# Compare streamed districts with a fresh single mesh in an independent layer.
const Layer = preload("res://map/building_district_layer.gd")
const MapData = preload("res://map/map_data.gd")
var failures := 0
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, what: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ", what)
		failures += 1

func triangles(root_mesh: MeshInstance2D, children: bool = true) -> PackedInt64Array:
	var result := PackedInt64Array()
	var nodes: Array = root_mesh.get_children() if children else []
	nodes.append(root_mesh)
	for item: MeshInstance2D in nodes:
		if item.mesh == null: continue
		var arrays: Array = item.mesh.surface_get_arrays(0)
		var vertices = arrays[Mesh.ARRAY_VERTEX]
		var uv = arrays[Mesh.ARRAY_TEX_UV]
		var colors = arrays[Mesh.ARRAY_COLOR]
		var indices = arrays[Mesh.ARRAY_INDEX]
		var keys := PackedInt64Array()
		for i in vertices.size():
			keys.append(hash([vertices[i], uv[i] if uv != null else null, colors[i] if colors != null else null]))
		for i in range(0,indices.size(),3):
			result.append(hash([keys[indices[i]],keys[indices[i+1]],keys[indices[i+2]]]))
	result.sort()
	return result

func compare(a, b) -> void:
	check(a.placed_counts == b.placed_counts and a.placements == b.placements, "Same visible lots")
	check(a.local_lane_count == b.local_lane_count and a.cottage_count == b.cottage_count, "Same street and cottage totals")
	# Towns can be submitted in a different order. Every textured triangle
	# has the same world coordinates, winding, color and UVs.
	for key: String in ["_lane_layer","_residential","_annexes","_academies","_smoke"]:
		check(triangles(a.get(key)) == triangles(b.get(key)), key + " geometry")
	var houses := triangles(a,false)
	for page in a._pages.values(): houses.append_array(triangles(page.shops,false))
	houses.sort()
	check(houses == triangles(b,false), "House geometry")

func run() -> void:
	var data := MapData.new()
	data.scenario = {"id":"japan_1400"}
	var sites := data._read_json("res://data/scenarios/japan_1400/building_districts.json")
	var buildings := {}
	for id: String in sites:
		var site: Array = sites[id]
		data.province_ids.append(id)
		data.centers[id] = Vector2(site[0],site[1])
		data.provinces[id] = {}
		data.visibility[id] = 2
		buildings[id] = {"Farm":4, "Smithy":1}
	check(buildings.size() >= 400, "Mainland districts")
	var a := Layer.new()
	var b := Layer.new()
	var view := {"visibility":data.visibility, "player_tag":"JMNG", "settlement_layout_seed":33, "settlement_buildings":buildings}
	for layer in [a,b]:
		root.add_child(layer)
		layer.configure(data)
		layer.set_smoke_zoom(15.)
	var live := view.duplicate()
	live.map_frame = 1
	a.apply_snapshot(live,true)
	b.apply_snapshot(view,true)
	check(a._pages.size()>1 and b._pages.is_empty(),"Live pages and independent contiguous reference")
	if a._pages.is_empty(): quit(1);return
	var id: String = data.province_ids[0]
	var other: Vector2i = a._pages.keys()[-1]
	var untouched = a._pages[other].shops.mesh
	var elapsed := 0
	for kind in [{"Farm":20,"Academy":1,"Smithy":1,"Gunsmith":1,"Barracks":1}, {}, {"Farm":10,"Smithy":1}, {"Academy":1,"Gunsmith":1,"Rice Granary":1}]:
		buildings = buildings.duplicate()
		if kind.is_empty(): buildings.erase(id)
		else: buildings[id] = kind
		live.settlement_buildings = buildings
		view.settlement_buildings = buildings
		var started := Time.get_ticks_usec()
		var delta := {}
		delta[id] = buildings.get(id)
		a.apply_snapshot(live,false,delta)
		elapsed += Time.get_ticks_usec() - started
		b.apply_snapshot(view,true)
		check(a._pages[other].shops.mesh == untouched, "Unchanged region used its original mesh")
		check(a.placed_counts == b.placed_counts, "Matching additions and removals")
		check((a._academies.mesh == null) == (b._academies.mesh==null), "Academy visibility")
		check(a._smoke_sources.size()==b._smoke_sources.size(), "Chimney count")
	compare(a,b)
	# Several remote updates coalesce, then materialise before the next draw.
	a.set_camera(20.,Vector2(50000,50000),Vector2(1600,900))
	var before := a.mesh_builds
	for kind in [{}, {"Farm":14,"Smithy":2}, {"Farm":30,"Academy":1}]:
		buildings = buildings.duplicate()
		if kind.is_empty(): buildings.erase(id)
		else: buildings[id] = kind
		live.settlement_buildings = buildings
		var delta := {}
		delta[id] = buildings.get(id)
		a.apply_snapshot(live,false,delta)
	check(a.mesh_builds == before and a._pending_pages.size()==1,"Coalesce distant district changes")
	view.settlement_buildings = buildings
	b.apply_snapshot(view,true)
	check(a.placed_counts == b.placed_counts,"Logical development is current off screen")
	a.set_camera(20.,Vector2(800,450)-data.centers[id]*20.,Vector2(1600,900))
	check(a.mesh_builds==before+1 and a._pending_pages.is_empty(),"Re-entering the page builds it once")
	compare(a,b)
	data.visibility[id] = 1
	a.apply_snapshot(live,true)
	b.apply_snapshot(view,true)
	check(not a.placed_counts.has(id) and a._pages.is_empty(),"Visibility reset clears all old nodes")
	compare(a,b)
	data.visibility[id] = 2
	live.settlement_layout_seed = 88
	view.settlement_layout_seed = 88
	a.apply_snapshot(live,false)
	b.apply_snapshot(view,false)
	check(a._pages.size()>1,"Stream resumes with new seed")
	compare(a,b)
	print("District checks ", checks, ", failures ", failures, ", mean single-district patch ",elapsed/4.0," us")
	quit(0 if failures == 0 else 1)
