extends SceneTree
## --script res://tools/regression_japan_clearance.gd -- --smoke
## Run graphically to read back the real packed MultiMesh transforms. The
## headless dummy renderer only exercises the lifecycle and batch checks.
const BASE := "res://data/scenarios/"
const Plans = preload("res://map/japan_waterworks.gd")
var map: Control
var checks := 0
var failures := 0
var graphical := false
var sites: Dictionary
var lengths := {}

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	graphical = DisplayServer.get_name() != "headless"
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		if failures < 10: printerr("FAIL ",label)
		failures += 1

func scenario(id: String) -> bool:
	var path := BASE+id+"/"
	return map.load_scenario(path+"map.json",path+"polygons.json")

func examples() -> Array:
	# Keep one high-impact case for every type, even if a future terrain
	# bake relocates objects from the original test provinces.
	var best := {}
	var scores := {}
	for id: String in sites:
		var deltas: Array = sites[id]
		check(deltas.size()==int(lengths.get(id,-2))+1,id+" clearance stages")
		var counts := {}
		for stage in deltas.size():
			var delta: Dictionary = deltas[stage]
			var trees: int = delta.get("trees",[]).size()
			counts.trees = counts.get("trees",0)+trees
			if stage==0: counts.dam = trees
			for key: String in delta.get("country",{}):
				var kind := key.get_slice(":",0)
				var amount: int = delta.country[key].size()
				counts[kind] = counts.get(kind,0)+amount
				if stage==0: counts.dam += amount
		for kind: String in counts:
			if counts[kind]>scores.get(kind,0):
				scores[kind] = counts[kind]
				best[kind] = id
	check(best.has("trees") and best.has("dam") and best.has("1"),"Cases include trees and countryside")
	print("Affected sites ",best)
	var unique: Array = []
	for id: String in best.values():
		if not id in unique: unique.append(id)
	return unique

func apply_level(id: String, level: int, sight := 2) -> void:
	var built := {}
	if level>=0:
		built[id] = {"River Dam":1, "Irrigated Rice":level}
	map.apply_state({"visibility":{id:sight}, "player_tag":map.data.owner(id), "settlement_buildings":built})

func batches(id: String) -> Dictionary:
	# Resolve global indices independently of the runtime clearance index.
	var result := {}
	for stage in sites[id].size():
		var delta: Dictionary = sites[id][stage]
		for tree in delta.get("trees",[]):
			var found := false
			for chunk: Dictionary in map.tree_layer._chunks:
				var slot := int(tree)-int(chunk.offset)
				if slot<0 or slot>=int(chunk.count): continue
				if chunk.node!=null:
					register(result,chunk.node,slot,stage)
					found = true
				break
			check(found,"Loaded crown "+str(tree))
		for key: String in delta.get("country",{}):
			var parts := key.split(":")
			var tile := Vector2i(int(parts[1]),int(parts[2]))
			var found := false
			for entry: Dictionary in map.countryside._batches.get(tile,[]):
				if entry.kind!=int(parts[0]) or entry.node==null: continue
				for slot in delta.country[key]: register(result,entry.node,int(slot),stage)
				found = true
			check(found,"Loaded countryside "+key)
	return result

func register(groups: Dictionary, node: MultiMeshInstance2D, slot: int, stage: int) -> void:
	if not groups.has(node):
		var original: Array[Transform2D] = []
		var mesh := node.multimesh
		if graphical:
			for i in mesh.instance_count: original.append(mesh.get_instance_transform_2d(i))
		groups[node] = {"mesh":mesh,"original":original,"slots":{}}
	var data: Dictionary = groups[node]
	check(not data.slots.has(slot) and slot>=0 and slot<data.mesh.instance_count,"Unique valid instance index")
	data.slots[slot] = stage

func verify(groups: Dictionary, stage: int, action: String) -> void:
	for node: MultiMeshInstance2D in groups:
		var info: Dictionary = groups[node]
		var mesh: MultiMesh = info.mesh
		check(node.multimesh==mesh,"Retained batch during "+action)
		if not graphical: continue
		var hidden := 0
		var required := 0
		var changed := 0
		for i in mesh.instance_count:
			var current := mesh.get_instance_transform_2d(i)
			if current.x.is_zero_approx() and current.y.is_zero_approx(): hidden += 1
			if info.slots.get(i,999)<=stage:
				required += 1
			elif not current.is_equal_approx(info.original[i]):
				changed += 1
		check(required==hidden and changed==0,"%s at level %d: %d hidden / %d expected, %d changed" % [action,stage,hidden,required,changed])

func exercise(id: String) -> void:
	var limit := int(lengths[id])
	apply_level(id,-1)
	map.show_waterworks(id)
	map.waterworks.preview("")
	var groups := batches(id)
	check(not groups.is_empty(),id+" sample")
	verify(groups,-1,"before")
	map.waterworks.preview(id)
	verify(groups,-1,"preview")
	map.waterworks.preview("")
	var builds: int = map.tree_layer.mesh_builds
	var rural_nodes: int = map.countryside.get_child_count()
	for stage in limit+1:
		apply_level(id,stage)
		verify(groups,stage,"build")
	apply_level(id,limit)
	map.apply_state({"date":{"day":1,"month":2,"year":1400}})
	verify(groups,limit,"duplicate and partial updates")
	apply_level(id,limit,1)
	verify(groups,-1,"fog")
	apply_level(id,limit)
	verify(groups,limit,"sight restored")
	check(builds==map.tree_layer.mesh_builds and rural_nodes==map.countryside.get_child_count(),"No rebuild during construction")
	map.fit_map()
	map.set_map_mode("Goods")
	map.set_map_mode("Political")
	map.show_waterworks(id)
	map.waterworks.preview("")
	verify(groups,limit,"camera and overlay")
	for stage in range(limit-1,-2,-1):
		apply_level(id,stage)
		verify(groups,stage,"remove")

func all_sites() -> void:
	# Validate the complete logical mask on the CPU, also under --headless.
	# Count overlapping claims separately in case a future map shares a prop.
	var expected := {}
	var levels := {}
	var seen := {}
	for id: String in sites:
		levels[id] = {"River Dam":1, "Irrigated Rice":lengths[id]}
		seen[id] = 2
		for delta: Dictionary in sites[id]:
			var chunks: Dictionary = delta.get("country",{}).duplicate()
			chunks["trees"] = delta.get("trees",[])
			for key: String in chunks:
				if not expected.has(key): expected[key] = {}
				for slot in chunks[key]:
					var i := int(slot)
					expected[key][i] = int(expected[key].get(i,0))+1
	var full := {"visibility":seen,"settlement_buildings":levels}
	map.apply_state(full)
	map.apply_state(full)
	var bindings: Dictionary = map.waterworks.clearance._groups
	for key: String in expected:
		var records: Dictionary = bindings.get(key,{})
		var valid: bool = records.size()==expected[key].size()
		for slot: int in expected[key]:
			valid = valid and records.has(slot) and records[slot].covers==expected[key][slot]
		check(valid,"All affected indices active for "+key)
	check(map.tree_layer.mesh_builds==0 and map.countryside.get_child_count()==0,"No strategic zoom uploads")
	map.apply_state({"settlement_buildings":{}})
	for key: String in bindings:
		check(bindings[key].values().all(func(item):return item.covers==0),"All sites released for "+key)

func run() -> void:
	root.content_scale_size = Vector2i(1420,940)
	root.size = root.content_scale_size
	var path := BASE+"japan_1400/irrigation_clearance.json"
	if not FileAccess.file_exists(path):
		printerr("No clearance index")
		quit(1)
		return
	sites = JSON.parse_string(FileAccess.get_file_as_string(path)).sites
	lengths = Plans.capacities()
	var ids := examples()
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	if ids.is_empty() or not scenario("japan_1400"):
		quit(1)
		return
	all_sites()
	for id: String in ids: exercise(id)
	var first: String = ids[0]
	var limit := int(lengths[first])
	apply_level(first,limit)
	check(scenario("japan_1400"),"Restart Japan with active works")
	await process_frame
	map.show_waterworks(first)
	map.waterworks.preview("")
	verify(batches(first),-1,"Japan restart")
	check(scenario("north_america"),"Switch to North America")
	await process_frame
	check(not map.tree_layer.active and map.countryside._batches.is_empty() and map.waterworks.drawings.is_empty(),"No Japan state on another map")
	check(scenario("japan_1400"),"Return to Japan")
	await process_frame
	apply_level(first,limit)
	check(map.tree_layer.mesh_builds==0 and map.countryside.get_child_count()==0,"No strategic zoom uploads")
	map.show_waterworks(first)
	map.waterworks.preview("")
	verify(batches(first),limit,"first upload after loading a developed province")
	print("Japan clearance ",checks," checks, ",failures," errors, renderer readback ",graphical)
	quit(1 if failures else 0)
