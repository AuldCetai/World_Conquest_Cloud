extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok: failures+=1
func frames(n: int=12) -> void:
	for i in n: await process_frame
func _initialize() -> void:
	create_timer(300).timeout.connect(func():printerr("FAIL GUI timed out");quit(1))
	run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	check(Native.invoke("ping").get("port_revision")==281,"Production native revision")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JMNG"),"Ming campaign starts with relocated art")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock()
	check(app._texture("res://"+"assets/backgrounds/global_research_1_v281.png")!=null,"Old saved texture prefix resolves through compatibility adapter")
	check(app._texture("res://Assets/flags/countries/JKUS.svg")!=null,"Retired flag URL resolves to its PNG")
	check(app.world_map._ming_heritage!=null,"Relocated map artwork retains Ming scenery")
	var cap: String=app.state.countries.JMNG.capital
	app._select_province(cap);await frames()
	var inspector=app._province_inspector
	check(inspector._capital_icon.visible,"Capital star beside environment icons")
	check(inspector._capital_icon.tooltip_text.contains("Ming"),"Capital tooltip names its nation")
	check(inspector._capital_icon.texture!=null,"Capital badge PNG loaded")
	var other: String=""
	for id: String in app.map_catalog.provinces:
		var p: Dictionary=app.map_catalog.provinces[id]
		if p.owner=="JMNG" and id!=cap and p.get("habitable",false):other=id;break
	app._select_province(other);await frames()
	check(not inspector._capital_icon.visible,"Noncapital hides star")
	app._select_province(cap);await frames()
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v281_capital_gui.png")
	var army: String=""
	for a: Dictionary in app.state.armies:
		if a.owner=="JMNG":army=str(a.id);break
	check(not army.is_empty(),"Ming army available")
	app._select_army(army,false);await frames()
	check(app._army_inspector.image.texture!=null,"Relocated regional army painting loads")
	check(app._army_inspector.image.stretch_mode==TextureRect.STRETCH_KEEP_ASPECT_CENTERED,"Army image fits without cropping or stretching")
	check(app._army_inspector.image.size.y<=150,"Army painting retains bounded sidebar height")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v281_army_gui.png")
	app._open_nation_management("Technology");await frames(25)
	var art=preload("res://ui/japan_technology_art.gd")
	var definitions: Dictionary=Native.read_json("res://data/content/japan_technologies.json")
	var covered:=0
	for e: Dictionary in definitions.entries:
		var painting: Texture2D=art.research(e)
		if painting!=null:covered+=1
	check(covered==definitions.entries.size(),"Global paintings cover all technologies and innovations")
	check(art.SHEETS[0].contains("global_research") and art.SHEETS[1].contains("global_research"),"Both old Japan-themed atlases replaced")
	var research=app._nation_panel.bodies.Technology.get_child(0)
	var unlocks: String=" ".join(research._training_unlocks("JP_MIL_01"))
	check(not unlocks.contains("Ashigaru") and not unlocks.contains("Yari"),"Research unlock captions use global military terms")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v281_technology_gui.png")
	app._nation_dialog.hide()
	app._open_mandate();await frames()
	var window: AcceptDialog=app.get_node("MandateWindow")
	var left: Control=window.find_child("EmperorColumn",true,false)
	var center: Control=window.find_child("ReformsColumn",true,false)
	var subjects: Control=window.find_child("TributaryColumn",true,false)
	check(left.find_child("GreatWall",true,false)!=null and center.find_child("GreatWall",true,false)==null,"Great Wall moved to left column")
	check(left.find_child("Landmarks",true,false)!=null,"Landmarks moved to left column")
	var works:=false
	for button in left.find_children("*","Button",true,false):
		if button.text=="Imperial Works":works=true
	check(works,"Imperial Works moved to left column")
	var cost: Label=window.find_child("MandateReformCost",true,false)
	check(cost!=null and cost.text.contains("75"),"Shared 75 Mandate cost text below score")
	var reforms_ok:=true
	for i in range(1,8):
		var button: Button=window.find_child("MandateReform%d"%i,true,false)
		reforms_ok=reforms_ok and button!=null and not button.text.contains("75")
	check(reforms_ok,"Reform buttons omit repeated costs")
	var displayed:=0
	var red_ok:=true
	for button in subjects.find_children("Flag_*","Button",true,false):
		if not button.text.ends_with("%"):continue
		displayed+=1
		var value:=float(button.text.get_slice("  ",1).trim_suffix("%"))
		if value<50:red_ok=red_ok and button.get_theme_color("font_color")==Color("#f2796e")
	check(displayed>0 and red_ok,"Tributary buttons show percentage and requested red below 50")
	check(app.state.mandate.get("effects",{}).has("yearly_prestige"),"Current Mandate effects exposed by native snapshot")
	check(window.size.y<root.size.y and window.size.x<root.size.x,"Mandate window fits viewport")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v281_mandate_gui.png")
	print("v281 actual GUI: ",checks," checks; ",failures," failures")
	quit(0 if failures==0 else 1)
