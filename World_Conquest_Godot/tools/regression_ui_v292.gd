extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Event=preload("res://ui/japan_event_panel.gd")
const Building=preload("res://ui/building_button.gd")
const Commands=preload("res://ui/army_action_art.gd")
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
	var valid:=true
	for key: String in Commands.KEYS:
		var texture: Texture2D=Commands.painting(key)
		valid=valid and texture!=null and texture==Commands.painting(key)
	check(valid,"All12 clear command symbols load and cache")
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
		check(inspector.get_node("ArmyActions/StopMovement").icon==Commands.painting("stop"),"Stop command uses clear hand symbol")
		check(inspector.get_node("ArmyActions/MergeAllArmies").icon==Commands.painting("merge_all"),"Merge all distinct from merge selected")
		check(not inspector.get_node("ArmyActions/ImpressPeasants").tooltip_text.is_empty(),"Impress tooltip/action retained")
		check(inspector.get_node("ArmyActions/StopMovement").get_theme_stylebox("normal").get_content_margin(SIDE_LEFT)==4,"Small command buttons give symbols room to read")
		await shot("v292_army_sidebar")
	app._show_building_site(str(app.state.countries.JASH.capital));await frames(15)
	check(app._province_inspector.buildings_selected(),"Actual Buildings tab open")
	var levels: Dictionary=app._province_inspector._last_view.province.get("buildings",{})
	valid=true
	var counted:=0
	for child: Node in app._building_grid.get_children():
		if child is Building and child.visible and child._status!=null:
			valid=valid and child._status.built==int(levels.get(child.building,0))
			counted+=1
	check(valid and counted>0,"Live badges match native completed building levels")
	check(app._road_builder._status!=null,"Road uses same retained level badge")
	await shot("v292_buildings")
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
	check(not empty._status.counter.visible,"No badge for zero completed levels")
	check(upgradable._status.built==2 and not upgradable._status.blocked and not upgradable._status.complete,"Completed level counted while upgrade open")
	check(shortage._status.blocked and not shortage._status.complete,"Resources produce red blocker overlay")
	check(technology.visible and technology._status.blocked and not technology._status.complete,"Other blockers remain red on existing buildings")
	check(maximum._status.complete and maximum.disabled,"Reached level cap produces green overlay")
	check(queued._status.built==2 and queued._status.counter.text=="2","Queued level excluded from badge")
	check(not only_queued._status.counter.visible,"First queued level is not a built level")
	var retained: Node=queued._status.counter
	queued.update_availability(q,true)
	check(queued._status.counter==retained,"Status changes retain the same counter control")
	check(maximum._status.mouse_filter==Control.MOUSE_FILTER_IGNORE and maximum._status.counter.mouse_filter==Control.MOUSE_FILTER_IGNORE,"Overlays do not intercept building actions/tooltips")
	check(maximum._status.counter.get_theme_color("font_color")==Color.WHITE,"Level counters use white text")
	await shot("v292_building_states_fixture")
	gallery.queue_free();await frames()
	var item: Dictionary={"type":"jp_choice","heading":"Event","title":"Envoys at the Court","description":"An envoy brings news from distant lands. The court must decide how to receive this opportunity.","category":"historical","options":[{"label":"Receive the envoy","enabled":true,"effects":[{"text_en":"Relations improve."}]},{"label":"Send a reply","enabled":true,"effects":[{"text_en":"Prestige rises."}]}]}
	for viewport: Vector2i in [Vector2i(1400,900),Vector2i(800,600)]:
		root.size=viewport;root.content_scale_size=viewport;await frames()
		var normal:=AcceptDialog.new();app.add_child(normal);Event.populate(app,normal,item);await frames(12)
		var normal_size:=normal.size
		check(normal.transparent and normal.transparent_bg,"Ordinary event has transparent outer viewport")
		check(normal.size.x<=viewport.x and normal.size.y<=viewport.y,"Ordinary event fits "+str(viewport))
		if viewport.x==1400:await shot("v292_event")
		normal.queue_free();await frames()
		var world:=AcceptDialog.new();app.add_child(world);var copy:=item.duplicate(true);copy.heading="World Event";Event.populate(app,world,copy);await frames(12)
		check(world.size==normal_size,"World/ordinary events share geometry at "+str(viewport))
		var trim: NinePatchRect=world.get_node("EventOrnament/GiltEventBorder/WorldEventPainting")
		check(not trim.draw_center and world.transparent_bg,"World frame keeps centre and outer viewport transparent")
		check(world.find_child("Choice1",true,false)!=null,"All event decisions retained")
		check(world.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Event tooltips white")
		var image: Image=world.get_texture().get_image()
		check(not image.is_empty() and image.get_pixel(0,0).a<.01,"Event outside corner genuinely transparent")
		if viewport.x==1400:await shot("v292_world_event")
		else:await shot("v292_world_event_small")
		world.queue_free();await frames()
	root.size=Vector2i(1400,900);root.content_scale_size=root.size;await frames()
	check(app.start_campaign(entry,"JM01"),"Chinese tributary campaign starts")
	await settle(app);app._sync_governing_entity()
	check(app._imperial_button.visible and app._imperial_button.icon==Governing.icon("mandate"),"Mandate opener uses jade dragon")
	print("v292 GUI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
