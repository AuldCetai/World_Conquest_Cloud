extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Event=preload("res://ui/japan_event_panel.gd")
const Building=preload("res://ui/building_button.gd")
const Controls=preload("res://ui/imperial_controls.gd")
const Governing=preload("res://ui/governing_art.gd")
var checks:=0
var failures:=0
func check(ok: bool,label: String)->void:
	checks+=1
	if ok:print("PASS "+label)
	else:failures+=1;push_error("FAIL "+label)
func frames(n: int=8)->void:
	for i in n:await process_frame
func shot(file: String)->void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/"+file+".png")
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func settle(app: Control)->void:
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames()
func tile(gallery: Control,label: String,building: String,quote: Dictionary)->Button:
	var column:=VBoxContainer.new();gallery.add_child(column)
	var heading:=Label.new();heading.text=label;heading.custom_minimum_size.x=125;heading.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;column.add_child(heading)
	var button=Building.new();button.building=building;column.add_child(button);button.set_japan_style(true)
	button.update_availability(quote,true)
	return button
func run()->void:
	check(Native.invoke("ping").get("port_revision")==293,"Combined native revision293")
	var valid:=true
	check(Governing.icon("imperial")!=null and Governing.icon("mandate")!=null,"Both court emblems load")
	check(Governing.icon("imperial")!=Governing.icon("mandate"),"Distinct Japanese and Chinese emblems")
	check(Governing.icon("mandate")==Governing.icon("mandate"),"Court emblem tiles retained")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JASH"),"Current Japan campaign starts")
	if failures:quit(1);return
	await settle(app)
	app._sync_governing_entity()
	check(app._imperial_button.visible and app._imperial_button.icon==Governing.icon("imperial"),"Japanese court opener uses chrysanthemum")
	var id: String=""
	for army: Dictionary in app.state.armies:
		if army.owner=="JASH":id=str(army.id);break
	app._select_army(id,false);await frames(12)
	var inspector=app.find_child("ArmyInspector",true,false)
	check(inspector!=null,"Real army sidebar opens")
	if inspector!=null:
		var stop: Button=inspector.get_node("ArmyActions/StopMovement")
		check(stop.icon==load("res://Assets/ui/army_actions/stop.png"),"Upstream stop command art")
		check(inspector.find_child("ImpressPeasants",true,false)==null,"Impress button absent from sidebar")
		check(inspector.find_child("CallCorePeasants",true,false)==null,"Retired core levy absent from sidebar")
		check(inspector.image.texture!=null,"Local regional painting retained")
		await shot("v293_army_sidebar")
	app._show_building_site(str(app.state.countries.JASH.capital));await frames(15)
	check(app._province_inspector.buildings_selected(),"Actual Buildings tab open")
	var counted:=0
	for child: Node in app._building_grid.get_children():
		if child is Building and child.visible:counted+=1
	check(counted>0,"Upstream building tiles visible in live sidebar")
	await shot("v293_buildings")
	var gallery:=HBoxContainer.new();gallery.position=Vector2(100,190);gallery.size=Vector2(1100,180);app.add_child(gallery)
	var q: Dictionary={"eligible":true,"can_build":true,"level":1,"max_level":5,"queued":0}
	var empty:=tile(gallery,"Not built","Smithy",q)
	q=q.duplicate();q.level=3
	var upgradable:=tile(gallery,"Level2 / upgrade","Smithy",q)
	q=q.duplicate();q.can_build=false;q.availability="resources"
	var shortage:=tile(gallery,"Level2 / resources","Smithy",q)
	q=q.duplicate();q.eligible=false;q.availability="technology"
	var technology:=tile(gallery,"Level2 / technology","Smithy",q)
	q=q.duplicate();q.level=6;q.max_level=5
	var maximum:=tile(gallery,"Level5 / maximum","Smithy",q)
	q={"eligible":false,"can_build":false,"level":4,"queued":1,"max_level":5,"availability":"busy"}
	var queued:=tile(gallery,"Level2 + queued","Smithy",q)
	q={"eligible":false,"can_build":false,"level":2,"queued":1,"max_level":5,"availability":"busy"}
	var only_queued:=tile(gallery,"Only queued","Smithy",q)
	await frames()
	check(empty._level_badge.is_empty(),"No completed level badge when unbuilt")
	check(upgradable._level_badge=="2","Upstream completed level badge")
	check(shortage._resource_shortage and shortage.disabled,"Resource blocker red and disabled")
	check(technology.visible and technology.disabled,"Existing technology-blocked tile stays visible")
	check(maximum.disabled,"Maximum building remains disabled")
	check(queued._level_badge=="2" and not queued._days_badge.is_empty(),"Queued work shows separate day counter")
	check(only_queued._level_badge.is_empty(),"Queued first level not counted completed")
	await shot("v293_building_states_fixture")
	gallery.queue_free();await frames()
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
	root.get_texture().get_image().save_png("res://reports/v293_council.png")
	dialog.queue_free();await frames()
	var item: Dictionary={"type":"jp_choice","heading":"Event","title":"Envoys at the Court","description":"An envoy brings news from distant lands. The court must decide how to receive this opportunity.","category":"historical","options":[{"label":"Receive the envoy","enabled":true,"effects":[{"text_en":"Relations improve."}]},{"label":"Send a reply","enabled":true,"effects":[{"text_en":"Prestige rises."}]}]}
	for viewport: Vector2i in [Vector2i(1400,900),Vector2i(800,600)]:
		root.size=viewport;root.content_scale_size=viewport;await frames()
		var normal:=AcceptDialog.new();app.add_child(normal);Event.populate(app,normal,item);await frames(12)
		var normal_size:=normal.size
		check(not normal.transparent,"Ordinary event keeps upstream panel")
		check(Rect2(Vector2.ZERO,Vector2(root.size)).encloses(root.get_stretch_transform()*Rect2(Vector2(normal.position),Vector2(normal.size))),"Ordinary event fits "+str(viewport))
		if viewport.x==1400:await shot("v293_event")
		normal.queue_free();await frames()
		var world:=AcceptDialog.new();app.add_child(world);var copy:=item.duplicate(true);copy.heading="World Event";Event.populate(app,world,copy);await frames(12)
		check(Rect2(Vector2.ZERO,Vector2(root.size)).encloses(root.get_stretch_transform()*Rect2(Vector2(world.position),Vector2(world.size))),"World event fits viewport "+str(viewport))
		var trim: NinePatchRect=world.get_node("EventOrnament/GiltEventBorder/WorldEventPainting")
		check(not trim.draw_center and world.transparent_bg,"World frame keeps centre and outer viewport transparent")
		check(world.find_child("Choice1",true,false)!=null,"All event decisions retained")
		check(world.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Event tooltips white")
		var image: Image=world.get_texture().get_image()
		check(not image.is_empty() and image.get_pixel(0,0).a<.01,"Event outside corner genuinely transparent")
		if viewport.x==1400:await shot("v293_world_event")
		else:await shot("v293_world_event_small")
		world.queue_free();await frames()
	root.size=Vector2i(1400,900);root.content_scale_size=root.size;await frames()
	check(app.start_campaign(entry,"JM01"),"Chinese tributary campaign starts")
	await settle(app);app._sync_governing_entity()
	check(app._imperial_button.visible and app._imperial_button.icon==Governing.icon("mandate"),"Mandate opener uses jade dragon")
	app._open_mandate();await frames(12)
	var court=app.find_child("MandateBackground",true,false)
	check(court!=null,"Local painted Mandate dashboard retained")
	await shot("v293_mandate")
	print("v293 GUI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
