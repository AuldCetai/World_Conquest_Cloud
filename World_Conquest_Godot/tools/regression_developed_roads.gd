extends SceneTree
## Real Native save/restore, road and local-lane thresholds, fog and GPU reuse.
const Native=preload("res://ui/native_campaign.gd")
const A="JPN-000632"
const B="JPN-000519"
var checks:=0
var failures: Array[String]=[]
var output_dir:="user://developed_roads_qa"
var map
var rules: Dictionary
var base: Dictionary
var images:=[]
var sample_points: Array[Vector2i]=[]

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--qa-output="):output_dir=argument.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()

func check(value: bool,message: String) -> void:
	checks+=1
	if not value:failures.append(message);printerr("FAIL ",message)

func settle() -> void:
	for frame in 4:await process_frame
	if DisplayServer.get_name()!="headless":await RenderingServer.frame_post_draw

func serializable(value: Variant) -> Variant:
	if value is float:
		var number:=float(value)
		return int(number) if number==floorf(number) and absf(number)<9007199254740992. else number
	if value is Dictionary:
		var result:={}
		for key: Variant in value:result[key]=serializable(value[key])
		return result
	if value is Array:
		var result:=[]
		for item: Variant in value:result.append(serializable(item))
		return result
	return value

func restored(level: int) -> Dictionary:
	var world: Dictionary=serializable(base.duplicate(true))
	world.provinces[A].development={"Agriculture":level,"Commerce":0,"Infrastructure":0}
	world.provinces[B].development={"Agriculture":1,"Commerce":2,"Infrastructure":2}
	world.provinces[A].buildings={"Farm":4,"Fort":1,"Market":4}
	world.people.rng_state=247123;world.world_systems.rng=244;world.events.rng=235
	world.developer={"reveal_map":true,"reveal_information":false,"accept_player_peace":true}
	var request:=rules.duplicate()
	request.save_json=JSON.stringify({"format":"world-conquest-godot-1","state":world})
	var snapshot:=Native.invoke("load",request)
	check(snapshot.get("ok",false),"actual edited save restores dev"+str(level)+": "+str(snapshot.get("message","")))
	return snapshot

func run() -> void:
	root.size=Vector2i(1400,900)
	map=preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_preset(Control.PRESET_TOP_LEFT)
	map.size=Vector2(root.size)
	await process_frame
	var folder:="res://data/scenarios/japan_1400/"
	check(map.load_scenario(folder+"map.json",folder+"polygons.json"),"real Japan map loads")
	rules=Native.rules();rules.map_json=FileAccess.get_file_as_string(folder+"map.json");rules.country="JASH";rules.seed=235
	rules.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	check(Native.invoke("start",rules).get("ok",false),"actual native campaign starts")
	base=Native.invoke("save").state
	var layer=map.road_layer
	check(layer.debug_stats().draw_calls==2,"province-clipped roads retain two draw calls")
	var batches: Array=layer.get_children()
	var previous: Dictionary
	for level: int in [5,6,9,10,5,0]:
		var snapshot:=restored(level)
		if not snapshot.get("ok",false):quit(1);return
		map.apply_state(snapshot)
		map.set_map_mode("Political")
		map.focus_province(A,16.)
		await settle()
		check(int(snapshot.settlement_development[A])==level,"native uses actual three-focus sum dev"+str(level))
		check(layer.is_paved(A)==(level>=6),"road threshold/up/down dev"+str(level))
		check(map.building_layer.is_lane_paved(A)==(level>=6),"local lane uses same live threshold dev"+str(level))
		check(not layer.is_paved(B),"neighbour dev5 stays dirt across same network")
		check(layer.mesh_builds==1 and layer.get_child(0)==batches[0] and layer.get_child(1)==batches[1],"native restore/dev changes never rebuild road meshes")
		check(map.building_layer.local_lane_count>0,"actual completed buildings expose local lanes")
		if DisplayServer.get_name()!="headless" and level in [5,6] and images.size()<2:
			RenderingServer.force_draw(false)
			var image:=root.get_texture().get_image()
			image.save_png(output_dir.path_join("Japan-road-dev"+str(level)+".png"))
			images.append(image)
		previous=snapshot
	var updates: int=layer.debug_stats().state_updates
	var local_updates: int=map.building_layer._road_state.updates
	for repeat in 100:
		layer.apply_snapshot(previous)
		map.building_layer.apply_snapshot(previous,false)
	check(layer.debug_stats().state_updates==updates and map.building_layer._road_state.updates==local_updates,"100 identical daily snapshots cause no lookup allocation/upload or mesh rebuild")
	var hidden: Dictionary=previous.duplicate(true)
	hidden.visibility[A]=1;hidden.settlement_development[A]=99
	map.apply_state(hidden)
	check(not layer.is_paved(A) and not map.building_layer.is_lane_paved(A),"fog1 never reveals a live paved upgrade even with unsolicited dev")
	hidden.visibility[A]=0;map.apply_state(hidden)
	check(not layer.is_paved(A),"unexplored province has no live paving")
	map.apply_state(restored(6))
	check(layer.is_paved(A),"returning to sight restores actual paved state")
	if images.size()==2:
		var roads:=Native.read_json(folder+"roads.json")
		for edge: Dictionary in roads.edges:
			for xy: Array in edge.points:
				var p:=Vector2(xy[0],xy[1])
				var screen: Vector2=map.world_to_screen(p)
				if Rect2(Vector2(30,30),map.size-Vector2(60,60)).has_point(screen) and map.data.pick(p)==A:
					sample_points.append(Vector2i(screen))
		var changed:=0
		for p: Vector2i in sample_points:
			var c1: Color=images[0].get_pixelv(p)
			var c2: Color=images[1].get_pixelv(p)
			if absf(c1.r-c2.r)+absf(c1.g-c2.g)+absf(c1.b-c2.b)>.025:changed+=1
		check(sample_points.size()>5 and changed>sample_points.size()*.25,"actual road pixels change between native dev5 dirt and dev6 stone")
	var other=preload("res://map/map_data.gd").new()
	other.scenario={"id":"japan_1400"};other.province_ids.assign([A]);other.provinces={A:{"development":{"Agriculture":2,"Commerce":2,"Infrastructure":2}}}
	var preview=preload("res://map/road_development.gd").new()
	preview.configure(other,[A])
	check(preview.paved(A),"observer-free editor preview uses authored development and visible roads")
	preview.apply_snapshot({"settlement_development":{},"visibility":{}},true)
	check(not preview.paved(A),"first real empty observation clears editor preview completely")
	var log:=FileAccess.open(output_dir.path_join("report.json"),FileAccess.WRITE)
	log.store_string(JSON.stringify({"checks":checks,"failures":failures,"road":layer.debug_stats(),"pixel_samples":sample_points.size()},"  "))
	print("DEVELOPED ROAD QA ",checks-failures.size(),"/",checks," PASS ",JSON.stringify(failures))
	quit(0 if failures.is_empty() else 1)
