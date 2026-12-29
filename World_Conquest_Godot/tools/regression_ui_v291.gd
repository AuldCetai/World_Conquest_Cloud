extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Art=preload("res://ui/army_art.gd")
const Actions=preload("res://ui/army_action_art.gd")
var checks:=0
var failures:=0
func check(ok: bool,label: String)->void:
	checks+=1
	if ok:print("PASS "+label)
	else:failures+=1;push_error("FAIL "+label)
func frames(n: int=8)->void:
	for i in n:await process_frame
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func run()->void:
	check(Native.invoke("ping").get("port_revision")==291,"Production native revision291")
	var book: Dictionary=Native.read_json("res://data/content/army_art.json").northern
	var valid:=true
	for region: String in book.regions:
		for year: int in [1400,1500,1600]:
			var tile: Texture2D=Art.painting(year,region)
			valid=valid and tile!=null and tile.get_width()>400
	check(valid and book.regions.size()==80,"All80 northern Regions resolve all3 era paintings")
	check(Art.painting(1479,"Greater Khingan")==Art.painting(1400,"Greater Khingan"),"Early artwork cached")
	check(Art.painting(1480,"Greater Khingan")==Art.painting(1560,"Greater Khingan"),"Middle era boundaries retained")
	check(Art.painting(1561,"Greater Khingan")!=Art.painting(1560,"Greater Khingan"),"Late era begins after1560")
	check(Art.painting(1400,"!unknown region!")==null,"Missing artwork retains explicit fallback")
	valid=true
	for action: String in Actions.KEYS:
		var tile: Texture2D=Actions.painting(action)
		valid=valid and tile!=null and tile.get_width()>300 and tile==Actions.painting(action)
	check(valid,"All12 command paintings load and retain textures")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"XURI"),"Published Three Guards campaign starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames()
	check(app.map_catalog.provinces.size()==8059,"8059 coordinated locations loaded")
	check(app.map_catalog.provinces.has("JPN-009673"),"New standardized province selectable in map catalog")
	var army_id: String=""
	for army: Dictionary in app.state.armies:
		if army.owner=="XURI":army_id=str(army.id);break
	check(not army_id.is_empty(),"Found real Three Guards army")
	app._select_army(army_id,false);await frames(15)
	var inspector=app.find_child("ArmyInspector",true,false)
	check(inspector!=null,"Real army sidebar opens")
	if inspector!=null:
		var actions=inspector.get_node("ArmyActions")
		valid=true
		for button: Button in actions.get_children():
			valid=valid and button.icon!=null and not button.tooltip_text.is_empty()
		check(valid,"Sidebar command pictures retain tooltips")
		check(inspector.image.texture!=null,"New northern army artwork fills sidebar image")
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v291_army_sidebar.png")
	var dialog:=AcceptDialog.new();dialog.name="AdvisorProbe";app.add_child(dialog)
	dialog.title="Council";dialog.size=Vector2i(920,650)
	var council=preload("res://ui/council_panel.gd").new();dialog.add_child(council);council.configure(app);dialog.popup_centered();await frames()
	var data: Dictionary=Native.invoke("actors")
	check(data.advisor_candidates.size()==3 and data.employed.is_empty(),"Three initial candidates and no employees")
	check(council.get_node("HireRandomAdvisor").disabled,"Full candidate pool disables search immediately")
	await council._advisor({"action":"release","person":data.advisor_candidates[0]});await frames()
	check(not council.get_node("HireRandomAdvisor").disabled,"Release immediately frees search button")
	await council._advisor({"action":"hire"});await frames()
	data=Native.invoke("actors")
	check(data.advisor_candidates.size()==3 and data.employed.is_empty(),"UI random search adds candidate only")
	await council._advisor({"action":"employ","person":data.advisor_candidates[0]});await frames()
	data=Native.invoke("actors")
	check(data.advisor_candidates.size()==2 and data.employed.size()==1,"Employ moves candidate into separate Council slot")
	check("1 / 3 employed" in council.get_node("AdvisorPoolSummary").text,"Council count updates immediately")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v291_council.png")
	var saved: Dictionary=Native.invoke("save")
	saved.state.administrative_setup_revision=286
	var payload: Dictionary=Native.rules()
	payload.map=Native.read_json(entry.map);payload.save=saved
	var refused: Dictionary=Native.invoke("load",payload)
	check(not refused.get("ok",false) and "Start a new campaign" in str(refused.get("message","")),"Older geography refused with explicit new-campaign guidance")
	check(Native.invoke("actors").employed.size()==1,"Refused load does not replace active test campaign")
	print("v291 GUI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
