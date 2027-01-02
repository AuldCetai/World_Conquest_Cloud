extends "res://tools/regression_frontier.gd"
var app: Control
func run() -> void:
	root.gui_embed_subwindows=true;root.set_disable_input(true);root.size=Vector2i(1420,900);root.content_scale_size=root.size
	app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup(app.scenarios[0].map);await settle();app._choose_setup_tag("JASH");app.setup_window.hide()
	check(app.start_campaign(app.scenarios[0],"JASH"),"Isolated campaign starts")
	app._pause_clock();app._resume_after_event=false;await settle()
	var first: Dictionary={}
	for army: Dictionary in app.state.armies:
		if army.owner==app.state.player_tag:first=army;break
	app._select_army(str(first.id));await settle()
	var actions: GridContainer=app._army_inspector.get_node("ArmyActions")
	check(actions.get_child(0)==app._army_inspector._replenish and actions.get_child(1).name=="ImpressPeasants","Refill and Impress adjacent")
	check(actions.get_node("ImpressPeasants").disabled,"Impress disabled in peace")
	check(actions.has_node("SplitArmy"),"Split command exists")
	var buildings=app._building_grid.get_children();var fit:=true
	for tile in buildings:
		if tile is Button and not tile.text.is_empty():
			tile.size=Vector2(86,58)
			fit=fit and tile.get_theme_font("font").get_string_size(tile.text,HORIZONTAL_ALIGNMENT_LEFT,-1,tile.get_theme_font_size("font_size")).x<=76
	check(fit,"Building captions fit compact buttons")
	var tile=preload("res://ui/building_button.gd").new();root.add_child(tile)
	tile.update_availability({"visible":true,"eligible":true,"can_build":false,"built":3,"max_level":3},true)
	check(tile._at_cap,"Completed maximum building uses green overlay")
	tile.update_availability({"visible":true,"eligible":true,"can_build":false,"built":2,"queued":1,"max_level":3,"availability":"resources"},true)
	check(not tile._at_cap and tile._resource_shortage,"Queued final level and shortages are not complete-green")
	tile.queue_free()
	app._show_diplomacy_dock("JUES");await settle()
	var dip=app._diplomacy_dock
	check(dip!=null,"Diplomacy opens")
	if dip!=null:
		check(dip.find_child("DiplomacyRuler",true,false)!=null,"Clickable ruler in diplomacy")
		check(dip._relations_summary.get_child_count()==5,"Allies subjects overlord and enemies have flag rows")
	app._close_diplomacy()
	var declare:=Native.invoke("declare_war",{"country":"JUES","casus_belli":"no_cb","goal":null,"allies":[]})
	check(declare.get("ok",false),"Test war declared")
	app._render_state(Native.invoke("snapshot"));app._open_peace("JUES");await settle()
	var panel=app._peace_dialog.find_child("PeaceOfferBuilder",true,false)
	check(panel!=null and panel.widgets.JUES.has("vassalization"),"Vassalization in peace screen")
	if panel==null:quit(1);return
	panel.widgets.JUES.gold.value=1;panel.widgets.JUES.demand_maps.button_pressed=true
	var draft: Dictionary=panel.prepare();check(draft.concessions.JUES.gold==1 and draft.concessions.JUES.demand_maps,"Draft records changes without sending")
	app._close_peace();await settle();app._open_peace("JUES");await settle()
	panel=app._peace_dialog.find_child("PeaceOfferBuilder",true,false)
	check(panel.widgets.JUES.gold.value==1 and panel.widgets.JUES.demand_maps.button_pressed,"Unsent draft restored")
	check(panel.prepare()==panel.prepare(),"Preparing preview repeatedly does not duplicate demands")
	var font: Font=panel.theme.get_font("font","CheckBox")
	check(font==ThemeDB.fallback_font and panel.theme.get_font_size("font_size","CheckBox")==16,"Readable peace font")
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png("res://reports/v302_peace.png")==OK,"Capture peace evidence")
	app._close_peace();app._select_army(str(first.id));await settle()
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png("res://reports/v302_army.png")==OK,"Capture army evidence")
	print("V302 focused UI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
