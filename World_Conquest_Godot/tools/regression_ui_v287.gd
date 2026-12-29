extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool,message: String)->void:
	checks+=1
	if ok:print("PASS ",message)
	else:failures+=1;printerr("FAIL ",message)
func frames(n: int=8)->void:
	for i in n:await process_frame
func shot(file: String)->Image:
	await RenderingServer.frame_post_draw
	var image:=root.get_texture().get_image()
	image.save_png("res://reports/"+file)
	return image
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func run()->void:
	check(Native.invoke("ping").get("port_revision")==287,"Production native revision 287")
	var grants := {"access_grants":{"A":99}}
	var access_panel := preload("res://ui/japan_diplomacy.gd")
	check(access_panel._access_terms(grants,"A","B",10)==PackedStringArray(["Our access  90 d"]),"Full duration for the beneficiary")
	check(access_panel._access_terms(grants,"B","A",99)==PackedStringArray(["Their access  1 d"]),"Last day for the granting country")
	check(access_panel._access_terms(grants,"A","B",100).is_empty(),"Expired passage disappears")
	check(access_panel._access_terms({"access_until":99},"B","A",99)==PackedStringArray(["Mutual access  1 d"]),"Legacy mutual passage")
	grants.access_until=101
	grants.access_grants.B=110
	check(access_panel._access_terms(grants,"A","B",100)==PackedStringArray(["Our access  2 d","Their access  11 d"]),"Overlapping treaties show both inclusive deadlines")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JM01"),"Current expanded campaign starts as imperial tributary")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames(20)
	var map=app.world_map
	var cap: String=app.state.countries.JM01.capital
	app._select_province(cap);await frames(10)
	check(app.sidebar.visible,"Province sidebar opens")
	var emblem=map.overlay_layer.capital_emblems
	check(emblem.z_index==0,"Capital markers stay in map plane below sidebar")
	var target: Vector2=app._province_inspector._preview.get_global_rect().get_center()+Vector2(45,0)
	map.offset=target-map.global_position-Vector2(map.data.centers[cap])*map.zoom;map._apply_camera();await frames()
	# Reproduce the old layering in memory only, then restore the actual fix.
	emblem.z_index=50;emblem.queue_redraw();await frames()
	var before:=await shot("v287_capital_sidebar_before.png")
	emblem.z_index=0;emblem.queue_redraw();await frames()
	var after:=await shot("v287_capital_sidebar_after.png")
	check(cap in emblem.drawn_capitals,"Own capital remains a valid visible map marker")
	# The panel lives in canvas coordinates, the capture in physical pixels.
	var sample := Vector2i(root.get_stretch_transform()*target)
	check(before.get_pixelv(sample)!=after.get_pixelv(sample),"Sidebar covers marker pixels that previously showed through")
	check(app._imperial_button.visible,"Emperor's tributary has governing-entity button")
	var mandate: Dictionary=Native.invoke("mandate_status").get("mandate",{})
	check(mandate.get("holder")=="JMNG" and not mandate.get("can_reform",true),"Tributary can view Mandate without Emperor-only reform permission")
	var options: Dictionary=Native.invoke("war_options",{"country":"JMNG"}).get("options",{})
	check(options.has("take_mandate"),"Take Mandate CB appears through public options")
	app._open_nation_management("Country");await frames(15)
	var country=app._nation_panel.bodies.Country.get_child(0)
	var council=country.get_node("Council");country.current_tab=council.get_index();await frames(12)
	check(council.get_child(0).name=="CouncilEffects","Council effects are above advisor list")
	check(council.find_children("HireRandomAdvisor","Button",true,false).size()==1,"One random-advisor hiring control")
	var advisors_before: Dictionary=Native.invoke("actors").persons
	var hire: Button=council.find_child("HireRandomAdvisor",true,false);hire.pressed.emit();await frames(40)
	var advisors_after: Dictionary=Native.invoke("actors").persons
	check(advisors_after.size()==advisors_before.size()+1,"Random named advisor created while paused")
	# Main replaces Nation Management content after an action. Inspect the live
	# panel rather than retaining the pre-action node in this probe.
	country=app._nation_panel.bodies.Country.get_child(0)
	council=country.get_node("Council")
	country.current_tab=council.get_index();await frames()
	check(council.find_child("HireRandomAdvisor",true,false)!=null,"Hire control remains after immediate refresh")
	await shot("v287_council_gui.png")
	app._open_nation_management("Estates");await frames(20)
	var estates=app._nation_panel.bodies.Estates.get_child(0)
	check(estates.cards.size()>0,"Estate rows remain present")
	for card: Control in estates.cards.values():
		check(card.find_child("EstateStats",true,false) is VBoxContainer,"Estate statistics form a column")
		check(card.find_child("ChoosePrivilege",true,false)!=null,"Every estate keeps a privilege chooser")
	await shot("v287_estates_gui.png")
	app._nation_dialog.hide()
	var body: VBoxContainer=app._dialog("Siege layout fixture")
	var window: AcceptDialog=body.get_meta("dialog")
	var panel=preload("res://ui/siege_panel.gd").new();panel.name="SiegePanel";body.add_child(panel)
	panel.configure(app,cap,window,{"ok":true,"siege":{"owner":"JM01","defender":"JMNG","men":700,"garrison":null,"fortified":true,"elapsed_days":12,"progress":23.5,"supply":45,"blockaded":true,"status":"insufficient_manpower","minimum_men":1000,"days_to_phase":2,"roll":6,"last_gain":17,"own_armies":[]}})
	app.PopupLayout.show_body(body);await frames()
	check(is_equal_approx(panel.progress.value,23.5),"Siege window progress shown")
	check("1,000" in panel.facts.text or "1000" in panel.facts.text,"Siege manpower halt explained")
	check("Unknown" in panel.facts.text,"Unknown enemy garrison stays hidden")
	check(not panel.withdraw.visible,"No withdrawal controls for unselected/non-owned force")
	check(map.get_signal_connection_list("siege_selected").size()==1,"Siege marker routes to dedicated window")
	await shot("v287_siege_layout_gui.png");window.queue_free();await frames()
	var declaration:=Native.invoke("declare_war",{"country":"JMNG","casus_belli":"take_mandate","allies":[]})
	check(declaration.get("ok",false),"Real tributary declaration uses new CB")
	app._render_state(Native.invoke("snapshot"));app._pause_clock();await frames()
	app._open_peace("JMNG");await frames(15)
	var terms: Array=app._peace_dialog.find_children("TakeMandate","CheckBox",true,false)
	check(terms.size()==2,"Both bilateral peace columns keep Mandate field")
	var visible_count:=0
	for term: CheckBox in terms:
		if term.visible:visible_count+=1
	check(visible_count==1,"Only Emperor's concession column offers title transfer")
	await shot("v287_mandate_terms_gui.png")
	print("v287 GUI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
