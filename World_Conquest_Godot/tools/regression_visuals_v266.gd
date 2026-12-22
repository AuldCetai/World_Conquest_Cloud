extends SceneTree
const Korea=preload("res://map/korea_architecture.gd")
var failures:=0
var checks:=0
var output:="C:/Riski/v266_ui"
func _initialize() -> void:run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func run() -> void:
	DirAccess.make_dir_recursive_absolute(output)
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 12:await process_frame
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JASH"),"Current full map starts")
	if failures:printerr(app.notice.text);quit(1);return
	app._pause_clock();app._resume_after_event=false
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	for i in 20:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var map=app.world_map
	var ports=map.harbor_layer
	var seen:={}
	for row: Dictionary in ports.records:seen[row.province]=true
	check(ports.records.size()==976,"All 976 port provinces retained")
	check(seen.size()==ports.records.size(),"At most one port survey per province")
	var chosen:=""
	for row: Dictionary in ports.records:
		if map.mines._plans.has(row.province) and map.data.provinces[row.province].get("region_pack")=="korea":chosen=row.province;break
	check(not chosen.is_empty(),"A province can contain both a mine and a port")
	if chosen.is_empty():quit(1);return
	var state={"player_tag":"JASH","settlement_buildings":{chosen:{"Mine":20,"Harbor":20}},"mine_limits":{chosen:20}}
	map.data.visibility[chosen]=2
	map.focus_province(chosen,7.)
	ports.apply_snapshot(state,true)
	map.mines.apply_snapshot(state,true)
	map.mines._draw_site(chosen)
	check(map.mines.drawings.size()==1,"One surveyed mine complex even at level 20")
	check(ports._plans.size()==1,"One port complex even at level 20")
	var arrays: Array=ports._batch.mesh.surface_get_arrays(0)
	check(arrays[Mesh.ARRAY_VERTEX].size()==ports._plans[chosen].vertices.size(),"Port mesh emitted once without duplicate copies")
	check(map.mines._levels[chosen].Mine==20 and ports.levels[chosen]==10,"Underlying levels preserved; existing port visual tier cap unchanged")
	var layer=map.building_layer
	var old_kinds: Array=layer._kinds.duplicate()
	layer._kinds.assign(["Mine","Harbor","Farm"])
	var plan={"points":[],"angles":[],"widths":[],"addresses":[],"first":0,"sites":{}}
	for i in 24:
		plan.points.append(Vector2(i,0));plan.angles.append(0.);plan.widths.append(1.);plan.addresses.append(str(i))
	layer._plans["TEST"]=plan
	var counts={"Mine":4,"Harbor":4,"Farm":4};var actual:={}
	for object: Dictionary in layer._objects("TEST",counts):actual[object.kind]=actual.get(object.kind,0)+1
	check(actual.get("Mine")==1 and actual.get("Harbor")==1,"Generic overflow lots cannot duplicate mines/ports")
	check(actual.get("Farm")==4,"Other building expansion remains available")
	layer._plans.erase("TEST");layer._kinds.assign(old_kinds)
	var joseon=map._korea
	var id: String=joseon._districts.keys()[0]
	var saved=joseon._mines.get(id)
	joseon._mines.erase(id)
	var streets=Korea.Brush.new();var yards=Korea.Brush.new();var tiles=Korea.Brush.new()
	joseon._district(id,joseon._towns[id],{"Mine":20},0,streets,yards,tiles,[])
	check(tiles.pts.size()==4,"Korean generic mine draws only one tile at level 20")
	if saved!=null:joseon._mines[id]=saved
	for i in 20:await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output.path_join("mine_and_port.png"))
	print("Synthetic high-level visual fixture province ",chosen,"; no native campaign buildings modified")
	print("PASS " if failures==0 else "FAIL ",checks," visual v266 checks; ",failures," failures")
	quit(0 if failures==0 else 1)
