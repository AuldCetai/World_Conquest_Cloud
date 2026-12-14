extends SceneTree
const Data=preload("res://map/map_data.gd")
var checks:=0
var failures:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 8:await process_frame
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/province_tint_v252/"+name+".png")
func run() -> void:
	root.size=Vector2i(1400,900)
	DirAccess.make_dir_recursive_absolute("res://reports/province_tint_v252")
	for mid: String in ["world_1400","north_america"]:
		var map=load("res://map/WorldMap.tscn").instantiate();root.add_child(map)
		map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		check(map.load_scenario("res://data/scenarios/"+mid+"/map.json","res://data/scenarios/"+mid+"/polygons.json"),mid+" loads")
		var data: WCMapData=map.data
		await settle()
		map.show_country_names=false;map.show_locations=false;map.show_armies=false;map.show_capitals=false
		var visibility:={}
		for id: String in data.province_ids:visibility[id]=2
		map.apply_state({"visibility":visibility})
		map.set_map_mode("Provinces")
		map.focus_province("WLD-003602" if mid=="world_1400" else "NAM-000380",8.0)
		await settle()
		var ids: Array=map.political_layer.province_meshes.keys()
		check(ids.size()>100,mid+" populated renderer meshes")
		for id: String in ids:
			map.political_layer.province_meshes[id].modulate.a=.11 if data.owner(id).to_lower()=="neutral" else .38
		await capture(mid+"_before")
		map.political_layer.refresh();await settle();await capture(mid+"_after")
		check(map.political_layer.province_meshes.keys()==ids,mid+" retains all mesh IDs")
		var correct:=true
		for id: String in ids:
			correct=correct and is_equal_approx(map.political_layer.province_meshes[id].modulate.a,.32 if data.owner(id).to_lower()=="neutral" else .72)
		check(correct,mid+" stronger province tint")
		map.set_map_mode("Political");await settle()
		var unchanged:=true
		for id: String in ids:unchanged=unchanged and is_equal_approx(map.political_layer.province_meshes[id].modulate.a,.11 if data.owner(id).to_lower()=="neutral" else .38)
		check(unchanged,mid+" Political unchanged")
		map.queue_free();await settle()
	print("BASELINE PROVINCE TINT ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
