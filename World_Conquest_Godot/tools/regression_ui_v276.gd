extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 20:await process_frame
	check(Native.invoke("ping").get("port_revision")==276,"Production native revision 276")
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JASH"),"Current campaign starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 25:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock()
	var declared:=Native.invoke("declare_war",{"country":"JKAM","casus_belli":"no_cb","goal":["battles",null],"allies":[]})
	check(declared.get("ok",false),"War fixture")
	if not declared.get("ok",false):printerr(declared);quit(1);return
	app._render_state(Native.invoke("snapshot"))
	var data:=Native.invoke("peace_offer",{"country":"JKAM"})
	var dialog:=AcceptDialog.new();app.add_child(dialog)
	dialog.title="Demand Maps validation"
	var panel=preload("res://ui/peace_panel.gd").new();dialog.add_child(panel)
	panel.configure(app,"JKAM",data,dialog)
	dialog.popup_centered(Vector2i(1200,680))
	for i in 8:await process_frame
	check(panel.widgets.JKAM.demand_maps is CheckBox and panel.widgets.JASH.demand_maps is CheckBox,"Map terms in both negotiation columns")
	panel.widgets.JKAM.demand_maps.button_pressed=true
	var offer: Dictionary=panel.prepare()
	check(offer.concessions.JKAM.demand_maps and not offer.concessions.JASH.demand_maps,"Demand shares accepting side's maps")
	check(panel.widgets.JKAM.demand_maps.tooltip_text.contains("Fog of War"),"Tooltip explains visibility boundary")
	var preview:=Native.invoke("peace_preview",{"offer":offer})
	check(preview.get("ok",false) and preview.costs.JKAM.demand_maps==10,"Native preview prices UI term")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v276_peace_gui.png")
	check(Native.invoke("developer_option",{"option":"accept_player_peace","enabled":true}).get("ok",false),"Developer acceptance for isolated commit fixture")
	check(Native.invoke("peace_commit",{"offer":offer}).get("ok",false),"Production map treaty commits")
	var args:=Native.rules();args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json");args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json";args.save_json=Native.invoke_raw("save")
	check(Native.invoke("load",args).get("ok",false),"Transferred knowledge saves and reloads")
	print("v276 actual GUI/native: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
