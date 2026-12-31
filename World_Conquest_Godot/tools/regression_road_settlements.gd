extends SceneTree
## Focused, disposable view of the actual campaign. No saves or UI state touched.
const A := "JPN-013191"
const B := "JPN-013214"
const DECK := "southern_span:00090"
const APOINT := Vector2(-2806.445395,6750.795633)
const BPOINT := Vector2(-2796.523422,6778.389918)
const OPEN := Vector2(-2795.74568,6728.894551)
const SOURCE := "res://data/scenarios/japan_1400/"
var data = preload("res://map/map_data.gd").new()
var roads = preload("res://map/intercity_roads_layer.gd").new()
var spans = preload("res://map/japan_bridge_layer.gd").new()
var carts = preload("res://map/japan_carts.gd").new()
var trade = preload("res://map/frontier_trade.gd").new()
var ming = preload("res://map/ming_towns.gd").new()
var checks := 0
var failures := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",label)

func refresh(empty: Dictionary, sight := false) -> void:
	var state := {"road_voids":empty,"visibility":data.visibility,"road_upgrades":{B:2},"settlement_development":{A:7}}
	var dirty: bool = data.update_road_settlements(state,PackedStringArray(),false)
	roads.apply_snapshot(state,sight or dirty)
	spans.apply_snapshot(state,sight or dirty)
	if sight or dirty:
		carts.refresh_sight()
		trade.refresh_settlements()

func run() -> void:
	if not data.load_files(SOURCE+"campaign_frontier.json",SOURCE+"polygons_current.json",false):
		printerr(data.errors)
		for layer in [roads,spans,carts,trade,ming]: layer.free()
		quit(1)
		return
	for pid: String in data.provinces: data.visibility[pid] = 2
	for layer in [roads,spans,carts,trade,ming]:
		root.add_child(layer)
		layer.configure(data)
	roads.bind_ming(ming)
	roads.set_zoom(14.)
	carts._load_paths()
	trade.set_camera(.15, Vector2(700,300), Vector2(1600,1200),"Markets")
	ming.set_camera(12.,Vector2(1636,-2048)*12.,Vector2(1100,800),"Political")
	refresh({},true)
	var marches := preload("res://map/japan_march_routes.gd").new()
	marches.configure(data)
	check(marches.between(A,B).size()>1,"unimproved march across a neutral frontier remains available")
	check(marches.between("JPN-007334","JPN-012987").size()>1,"ferry interpolation remains available")
	check(not trade._shown.is_empty(),"market overlays load")
	check(not ming._shown.is_empty(),"streamed Ming roads load")
	check(roads.road_at(OPEN,.25)==A,"adjacent inhabited link remains selectable")
	check(roads.road_at(APOINT,.25)=="" and roads.road_at(BPOINT,.25)=="","both half-links hidden")
	check(not spans._displayed.has(DECK),"bridge on settled bank hidden")
	check(not roads.is_paved(B) and roads.upgrade_level(B)==0,"neutral improvements suppressed")
	check(carts.multimesh != null and carts._members[0].a > .5,"settled cart")
	data.set_province_control(B,"owner",data.owner(A))
	refresh({})
	check(roads.road_at(APOINT,.25)==A and roads.road_at(BPOINT,.25)==B,"settlement reconnects both halves")
	check(spans._displayed.has(DECK),"settlement restores bridge")
	check(roads.upgrade_level(B)==2,"upgrade available")
	refresh({B:true,"JPN-000362":true})
	check(roads.road_at(APOINT,.25)=="" and not spans._displayed.has(DECK),"depopulation hides link and bridge")
	check(carts._members[0].a<.5,"depopulation hides cart")
	refresh({})
	check(roads.road_at(APOINT,.25)==A,"repopulation restores")
	data.set_province_control(B,"owner","Neutral")
	refresh({})
	check(roads.road_at(APOINT,.25)=="" and roads.road_at(BPOINT,.25)=="","owner reset closes road")
	var uploads: int = roads._road_state.updates
	for i in 10: refresh({})
	check(uploads==roads._road_state.updates and roads.mesh_builds==1,"unchanged snapshots retain geometry and texture")
	print("ROAD_SETTLEMENTS checks=",checks," failures=",failures," bridges=",spans.displayed_bridges," slots=",data.road_chart.slots.size())
	quit(int(failures>0))
