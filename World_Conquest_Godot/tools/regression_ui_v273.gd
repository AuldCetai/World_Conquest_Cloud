extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var failures:=0
var checks:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func capture(name: String) -> void:
	for i in 5:await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/seaways_v273/"+name+".png")
func run() -> void:
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED
	root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 20:await process_frame
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app._title.get_node("VersionCounter").text=="v273","Version counter")
	check(app.start_campaign(entry,"JMNG"),"Full coastal campaign starts in actual UI")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var map=app.world_map
	check(map.data.province_ids.size()==8043 and map.data.errors.is_empty(),"All 8,043 geometries load")
	var border=map.border_layer
	check(border._country_edge_active.size()==int(Native.read_json("res://reports/seaways_v273/summary.json").edges),"Authoritative global edge table replaces original cached edges")
	var inland:=0;var wrong:=0;var cross:=0
	for i in border._country_edge_active.size():
		var a: String
		var b: String
		if not border.packed_edges.is_empty():
			a=map.data.province_ids[int(border.packed_edges[i*6+4])]
			var right:=int(border.packed_edges[i*6+5])
			b=map.data.province_ids[right] if right>=0 else ""
		else:
			a=border.edges[i][2];b=border.edges[i][3]
		var active: bool=not b.is_empty() and not map.data.is_water(a) and not map.data.is_water(b) and map.data.owner(a)!=map.data.owner(b)
		if int(border._country_edge_active[i])!=int(active):wrong+=1
		if active:
			inland+=1
			if map.data.provinces[a].get("region_pack","")!=map.data.provinces[b].get("region_pack",""):cross+=1
	check(wrong==0 and inland>1000 and cross>2000,"Every inland owner boundary active; coastal edges excluded")
	var changed: String=app.state.countries.JMNG.capital
	var prior: String=map.data.owner(changed)
	map.data.set_province_control(changed,"owner","JASH")
	border.patch_owners(PackedStringArray([changed]))
	check(border._owner_signature[map.data.province_ids.find(changed)]=="JASH","Packed ownership changes update retained national borders")
	map.data.set_province_control(changed,"owner",prior)
	border.patch_owners(PackedStringArray([changed]))
	var retained:=PackedInt64Array()
	for item: MeshInstance2D in border._country_batches.values():retained.append(item.get_instance_id())
	map.focus_province(app.state.countries.JMNG.capital,1.3)
	for i in 5:await process_frame
	var after:=PackedInt64Array()
	for item: MeshInstance2D in border._country_batches.values():after.append(item.get_instance_id())
	check(retained==after,"Camera movement retains national border meshes")
	map.set_weather_enabled(false)
	await capture("inland_borders_gui")
	var sea:=""
	for id: String in map.data.province_ids:
		if map.data.is_water(id) and map.data.provinces[id].get("name","")!="Arctic Sea":sea=id;break
	app._select_province(sea)
	for i in 3:await process_frame
	check(app.selected_province==sea,"Restored sea zone can be selected")
	for role: String in app.agent_buttons:
		var tooltip: String=app.agent_buttons[role].tooltip_text
		check(tooltip.contains("Purposes:") and tooltip.length()>130,"Live "+role+" purpose tooltip")
	app._clear_selection();app._open_mandate()
	for i in 8:await process_frame
	var dialog: AcceptDialog=app.get_node("MandateWindow")
	var panel=dialog.get_node("MandateCourt")
	check(dialog.size.x<=1600*.83 and dialog.size.y<=900*.83,"Mandate fits Imperial Court viewport bounds")
	check(absf(float(dialog.size.x)/dialog.size.y-1672./941.)<.01,"Mandate matches Imperial Court aspect")
	var left: Control=panel.find_child("EmperorColumn",true,false)
	var right: Control=panel.find_child("TributaryColumn",true,false)
	check(left.global_position.x<right.global_position.x,"Emperor left, tributaries right")
	check(panel.get_node("MandateBackground").texture!=null,"Generated background is loaded")
	check(panel.find_child("MandateReform7",true,false)!=null,"Seven shared imperial reforms retained")
	await capture("mandate_gui")
	dialog.queue_free()
	app._open_nation_management("Country")
	for i in 8:await process_frame
	var board: Control=app._nation_dialog.find_child("ValuesBoard",true,false)
	check(board!=null,"Values board in Nation Management")
	if board!=null:
		var tabs: TabContainer=board.get_parent().get_parent()
		tabs.current_tab=board.get_parent().get_index()
		for i in 5:await process_frame
		check(board.painting!=null and board.buttons.size()==8,"Renaissance painting and eight framed labels loaded")
		var ring:=PackedVector2Array()
		for i in 8:ring.append(board._center+Vector2.from_angle(-PI/2.+i*TAU/8.)*board._radius)
		var overlap:=false
		for button: Button in board.buttons:
			var r:=Rect2(button.position,button.size)
			var box:=PackedVector2Array([r.position,r.position+Vector2(r.size.x,0),r.end,r.position+Vector2(0,r.size.y)])
			overlap=overlap or not Geometry2D.intersect_polygons(ring,box).is_empty()
			check(button.tooltip_text.contains("Per tier:") and button.tooltip_text.contains("opposite direction"),"Value tradeoff tooltip: "+button.text)
		check(not overlap,"No label buttons obscure the octagon")
		await capture("values_gui")
	app._nation_dialog.queue_free()
	for i in 3:await process_frame
	var war: Dictionary=Native.invoke("declare_war",{"country":"JASH","casus_belli":"no_cb","goal":["battles",null],"allies":[]})
	check(war.get("ok",false),"Peace UI fixture declares a legal war")
	app._render_state(Native.invoke("snapshot"))
	app._open_peace("JASH")
	for i in 5:await process_frame
	var peace=app._peace_dialog.find_child("PeaceOfferBuilder",true,false)
	check(peace!=null,"Bilateral peace builder opens")
	if peace!=null:
		check(peace.widgets.JASH.tributary!=null and not peace.widgets.JASH.tributary.disabled,"Become-tributary checkbox available for independent parties")
		check(not peace.widgets.JMNG.release_subjects.is_empty(),"Emperor's existing subjects can be selected for release")
		var prepared: Dictionary=peace.prepare()
		check(prepared.concessions.JASH.has("tributary") and prepared.concessions.JMNG.has("release_subjects"),"UI serializes both new peace terms")
		await capture("peace_subjects_gui")
	print("GPU sample: draw calls=",Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME)," texture bytes=",Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED))
	print("v273 actual GUI: ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
