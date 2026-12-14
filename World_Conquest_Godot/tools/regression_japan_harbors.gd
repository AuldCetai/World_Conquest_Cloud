extends SceneTree
# In-memory campaign with a real 90-day project. Later levels start on the
# last construction day so the test need not simulate another 810 days.
const Native = preload("res://ui/native_campaign.gd")
const Closeup = preload("res://map/japan_closeup.gd")
const Save = preload("res://tools/native_save_fixture.gd")
const SCENARIO := "res://data/scenarios/japan_1400/"
const PORT := "JPN-000391"
const INLAND := "JPN-000632"
var errors := PackedStringArray()
var checks := 0
var rules: Dictionary
var map
var output := "user://"

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):
			output = arg.trim_prefix("--qa-output=")
	call_deferred("run")

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		errors.append(message)
		printerr(message)

func restore(raw: String) -> Dictionary:
	var request := rules.duplicate()
	request.save_json = raw
	var out := Native.invoke("load",request)
	check(out.get("ok",false),"Save restore " + str(out.get("message","")))
	return out

func capture(level: int) -> void:
	if DisplayServer.get_name() == "headless":
		return
	for site: Dictionary in map.harbor_layer.records:
		if site.province != PORT:
			continue
		map.focus_province(PORT,16.0)
		map.offset = map.size*.5 - map.zoom*Vector2(site.point[0],site.point[1])
		map._apply_camera()
		await process_frame
		await RenderingServer.frame_post_draw
		var shot := root.get_texture().get_image().get_region(Rect2i(190,100,580,440))
		check(shot.save_png(output.path_join("Kobe-%02d.png"%level))==OK,"Save port preview")

func verify_fishing(state: Dictionary) -> void:
	var ports = map.harbor_layer
	var boats = ports._fishing
	check(boats.shown.get(PORT,0) == 7, "Kobe has seven surveyed fishing boats")
	var retained = boats.mesh
	ports.set_zoom(3.43)
	check(not boats.visible,"No fishing boats at regional zoom")
	ports.set_zoom(4.2)
	check(boats.visible,"Boats stay visible at the extended close-up range")
	ports.set_zoom(24.)
	check(boats.visible and retained != null,"Near zoom shows the fishing batch")
	Closeup.enabled = false
	ports.set_zoom(24.)
	check(not boats.visible,"Classic view hides the fishing batch")
	Closeup.enabled = true
	ports.set_zoom(24.)
	check(boats.visible and boats.mesh == retained,"Toggle reuses the boat mesh")
	var visibility: Dictionary = state.visibility.duplicate()
	visibility["JPN-000087"] = 1
	map.apply_state({"visibility":visibility})
	check(boats.shown.get(PORT,0) == 2,"Only the boat in the visible sea zone remains")
	visibility[PORT] = 1
	map.apply_state({"visibility":visibility})
	check(not boats.shown.has(PORT),"No boats reveal a port through fog")
	map.apply_state(state)
	check(boats.shown.get(PORT,0) == 7,"Fishing boats return with visibility")

func run() -> void:
	root.content_scale_size = Vector2i(960,640)
	root.size = root.content_scale_size
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_preset(Control.PRESET_TOP_LEFT)
	map.size = Vector2(root.size)
	check(map.load_scenario(SCENARIO+"map.json",SCENARIO+"polygons.json"),"Load Japan")
	rules = Native.rules()
	rules.map_json = FileAccess.get_file_as_string(SCENARIO+"map.json")
	rules.country = "JASH"
	rules.seed = 235
	rules.event_rules_json = JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	var started := Native.invoke("start",rules)
	if not started.get("ok",false):
		printerr(started.get("message","Start error"))
		quit(1)
		return
	map.apply_state(started)
	map.set_display_options({"show_armies":false,"show_country_names":false})
	var coast: Array = Native.read_json("res://data/content/trade_type_1.json").japan_coast
	check(map.harbor_layer.records.size()==coast.size(),"Each coastal province has a site")
	for site: Dictionary in map.harbor_layer.records:
		check(coast.has(site.province),"No harbor model in an inland province")
	check(not Native.invoke("build",{"province":INLAND,"building":"Harbor"}).ok,"Reject inland harbor")
	var initial: Dictionary = Native.invoke("save").state
	initial.countries.JASH.treasury=5000
	initial.military.ai_war_enabled=false
	initial.events.pending=[]
	map.apply_state(restore(Save.encode(initial)))
	var order := {"province":PORT,"building":"Harbor"}
	for level in range(1,11):
		var inspect := Native.invoke("inspect",{"province":PORT,"building_previews":true})
		var preview: Dictionary = inspect.get("building_previews",{}).get("Harbor",{})
		check(preview.get("can_build",false) and preview.get("net",0)>0 and preview.get("craft_bonus",0)>0,"Positive harbor preview")
		var result := Native.invoke("build",order)
		check(result.ok and result.get("days",0)==90,"Start project " + str(result))
		if not result.ok:
			break
		check(not Native.invoke("build",order).ok,"Prevent duplicate projects")
		if level > 1:
			var world: Dictionary=Native.invoke("save").state
			world.building_projects[PORT].Harbor.progress=89
			map.apply_state(restore(Save.encode(world)))
		else:
			var tick:=Native.invoke("advance",{"days":89})
			# Pause-aware campaigns can stop before day 89 for a diplomatic choice.
			for attempt in 48:
				if not tick.get("ok",false): break
				var left:=int(initial.day)+89-int(tick.day)
				if not tick.get("events",[]).is_empty():
					tick=Native.invoke("event",{"option":0})
				elif left>0:
					tick=Native.invoke("advance",{"days":left})
				else:
					break
			check(tick.ok and int(tick.get("day",0))==int(initial.day)+89,"First 89 simulation days")
			if not tick.ok: break
			map.apply_state(tick)
		check(int(map.harbor_layer.levels.get(PORT,0))==level-1,"No early appearance")
		var next:=Native.invoke("advance",{"days":1,"compact_snapshot":true})
		if not next.ok:
			check(false,str(next))
			break
		map.apply_state(next)
		check(int(map.harbor_layer.levels.get(PORT,0))==level,"Completed docks level %d" % level)
		var view:=Native.invoke("inspect",{"province":PORT})
		var goods:Dictionary=view.get("harbor_goods",{})
		check(goods.get("fish",0)>0 and is_equal_approx(float(goods.get("fish",0)),12.0*float(goods.get("pearls",0))),"Both outputs are valued")
		check(view.get("harbor_net",0)>0 and float(view.economy.exports)>=.30*level-1e-5,"Net income and export capacity")
		if level in [1,5,10]:
			await capture(level)
	check(not Native.invoke("build",order).ok,"Level 10 is the cap")
	var frozen:=Native.invoke_raw("save")
	for i in 10: check(Native.invoke("remove_building",order).ok,"Remove a level")
	map.apply_state(Native.invoke("snapshot"))
	check(not map.harbor_layer.levels.has(PORT),"Removing all levels restores the coast")
	check(not map.harbor_layer._fishing.shown.has(PORT),"Removed harbor leaves no fishing craft")
	var reloaded := restore(frozen)
	map.apply_state(reloaded)
	check(map.harbor_layer.levels.get(PORT,0)==10,"Reload restores full harbor")
	verify_fishing(reloaded)
	print("PASS " if errors.is_empty() else "FAIL ",checks," Japan harbor checks ",errors)
	map.free()
	quit(0 if errors.is_empty() else 1)
