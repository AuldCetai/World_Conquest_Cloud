extends SceneTree
# Empty tactical frames should defer off-screen work without dropping records.
const HOME := "JPN-000632"
const NEAR := "JPN-000633"
var errors := 0
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ", label)
		errors += 1

func run() -> void:
	var map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	map.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	await process_frame
	var folder := "res://data/scenarios/japan_1400/"
	if not map.load_scenario(folder+"map.json", folder+"polygons.json"):
		quit(1)
		return
	var overlay = map.overlay_layer
	var markers = overlay.army_markers
	var sight := {}
	for id in map.data.province_ids: sight[id] = 2
	var foot := {"id":"a","owner":"JASH","province":HOME,"men":1200}
	var marcher := {"id":"b","owner":"JASH","province":HOME,"men":800,"travel":{
		"route":[HOME, NEAR],"source":HOME,"target":NEAR,"progress":.43,
		"leg_days_remaining":4,"days_remaining":4,"battle_forecast":"expected","expected_battle_target":NEAR}}
	map.apply_state({"visibility":sight, "player_tag":"JASH", "armies":[foot, marcher]})
	map.focus_province(HOME, 20.)
	var home: Vector2 = map.offset
	map._pan(Vector2(-5200,0))
	markers.invalidate()
	check(markers.defer_empty_draw(overlay),"Distant layout deferred")
	check(not markers.needs_march_frame() and markers.hit_boxes().is_empty(),"No hidden redraws or stale hits")
	map._pan(Vector2(50,0))
	check(markers.defer_empty_draw(overlay),"Retain deferred layout across a pan")
	check(markers.forecasts.size()==1 and markers.records.size()==2,"Inspection materializes distant sword and cards")
	check(not markers.records[0].on_screen and not markers.records[1].on_screen,"Both cards remain off screen")
	markers.invalidate()
	var key := HOME+"|"+NEAR
	var center: Vector2 = map.screen_to_world(overlay.size*.5)
	overlay.marches._paths[key] = PackedVector2Array([map.data.centers[HOME],center,map.data.centers[NEAR]])
	check(not markers.defer_empty_draw(overlay),"Visible route bend with distant endpoints")
	overlay.refresh_army_layout()
	check(markers.needs_march_frame(),"Crossing leg remains animated")
	map.set_armies([foot])
	check(markers.defer_empty_draw(overlay),"Distant stationary army deferred")
	map._pan(home-map.offset)
	check(not markers.defer_empty_draw(overlay),"Reentering view wakes stationary army")
	overlay.refresh_army_layout()
	check(markers.records.size()==1 and markers.records[0].on_screen,"Reentering sees latest snapshot")
	check(overlay.pick_army(markers.records[0].body_rect.get_center())=="a","Reentering card can be picked")
	print("Empty-view army checks ", checks, ", failures ", errors)
	quit(1 if errors else 0)
