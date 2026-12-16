extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Labels=preload("res://map/static_location_labels.gd")
var checks:=0
var failures:=0
var metrics: Dictionary={}
func _initialize() -> void:run.call_deferred()
func check(ok: bool, message: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",message)
func settle() -> void:
	for i in 16:await process_frame
func capture(name: String) -> void:
	if DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/ui_v254/"+name+".png")
func frame_sample(overlay: Control) -> float:
	var times: Array[float]=[]
	for i in 24:
		var tick:=Time.get_ticks_usec()
		overlay.queue_redraw();await RenderingServer.frame_post_draw
		times.append((Time.get_ticks_usec()-tick)/1000.0)
	times.sort()
	return times[times.size()/2]
func run() -> void:
	DirAccess.make_dir_recursive_absolute("res://reports/ui_v254")
	var marker:=FileAccess.open("res://reports/ui_v254/.gdignore",FileAccess.WRITE);marker.close()
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup("res://data/scenarios/japan_1400/map.json");await settle();app._choose_setup_tag("JASH");await settle()
	check("Ashikaga" in app._setup_identity.text and "Yoshimochi" in app._setup_identity.text,"Selected flag has realm and starting ruler")
	check(app._setup_identity.get_parent()==app.setup_flag.get_parent(),"Name and ruler next to chosen flag")
	await capture("selection_identity")
	app.setup_window.hide()
	# Public Japan-only choice stays intact. The harness directly loads each
	# maintained map to exercise the shared UI/renderer and native interfaces.
	var requested_map:=""
	for arg: String in OS.get_cmdline_user_args():
		if arg.begins_with("--map="):requested_map=arg.trim_prefix("--map=")
	for map_id: String in ["japan_1400","world_1400","north_america"]:
		if not requested_map.is_empty() and requested_map!=map_id:continue
		var catalog: Dictionary=Native.read_json("res://data/scenarios/"+map_id+"/map.json")
		var tag:=""
		for id: String in catalog.provinces:
			var p: Dictionary=catalog.provinces[id]
			if p.get("habitable",false) and not p.get("water",false) and p.get("owner","Neutral")!="Neutral":tag=p.owner;break
		if map_id=="japan_1400":tag="JASH"
		var entry: Dictionary={"id":map_id,"map":"res://data/scenarios/"+map_id+"/map.json","polygons":"res://data/scenarios/"+map_id+"/polygons.json","ready":true}
		var payload: Dictionary=app.rule_data.duplicate()
		payload.map_json=FileAccess.get_file_as_string(entry.map);payload.country=tag;payload.seed=254
		payload.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
		var response:=Native.invoke("start",payload)
		check(response.get("ok",false),"Start native "+map_id)
		if not response.get("ok",false):printerr(response);continue
		check(app._open_map(entry,response),"Shared UI opens "+map_id)
		app._pause_clock();await settle()
		for popup: Window in app.get_viewport().get_embedded_subwindows():popup.hide()
		var capital: String=app.state.countries[tag].capital
		if capital.is_empty():
			for id: String in catalog.provinces:
				if catalog.provinces[id].get("owner")==tag:capital=id;break
		app._select_province(capital);await settle()
		var short_name: String=catalog.countries[tag].get("short_name",catalog.countries[tag].name)
		check(app.realm_name.text==short_name,"Infobar short name "+map_id)
		var close: Button=app._province_inspector._preview.get_node("CornerControls/CloseSelection")
		check(close.is_visible_in_tree() and close.get_global_rect().end.x<=app.sidebar.get_global_rect().end.x,"Province X inside sidebar corner "+map_id)
		var before: Array=[]
		for label: Label in [app.treasury_label,app.manpower_label,app.stability_label,app.prestige_label,app.infamy_label,app.corruption_label,app.date_label]:before.append(label.get_global_rect())
		for label: Label in [app.treasury_label,app.manpower_label,app.stability_label,app.prestige_label,app.infamy_label,app.corruption_label]:label.text=label.text.get_slice("\n",0)+"\n9999999999999.99"
		await settle()
		var stable:=true;var i:=0
		for label: Label in [app.treasury_label,app.manpower_label,app.stability_label,app.prestige_label,app.infamy_label,app.corruption_label,app.date_label]:
			stable=stable and label.get_global_rect()==before[i];i+=1
		check(stable,"Infobar rectangles unchanged by large values "+map_id)
		check(app.find_child("FixedInfobar",true,false).get_global_rect().end.x<=root.size.x+1,"Infobar fits viewport "+map_id)
		app._render_state(Native.invoke("snapshot"));await settle()
		var sample: Label=app._label(app,tag+" / [url="+tag+"]"+tag+"[/url] / scenario game")
		await settle()
		check(sample.text==short_name+" / [url="+tag+"]"+short_name+"[/url] / historical setting chronicle","Display names, terminology and internal BBCode target preserved "+map_id)
		sample.queue_free()
		var flag: Texture2D=app.world_map.data.flag(tag)
		check(flag!=null and flag.get_image().has_mipmaps(),"Full-source mipmapped flag "+map_id)
		var people:=Native.invoke("persons")
		var legitimate: bool=not people.get("persons",{}).is_empty()
		for person: Dictionary in people.get("persons",{}).values():legitimate=legitimate and person.has("legitimacy")
		check(legitimate,"Legitimacy exposed for court persons "+map_id)
		var options:=OptionButton.new();options.add_item(tag);options.set_item_metadata(0,tag);app.add_child(options);await settle()
		check(options.get_item_text(0)==short_name and options.get_item_metadata(0)==tag,"Country selector shows name without changing action metadata "+map_id)
		options.queue_free()
		var region_header: Label=app._province_inspector._fields.region.get_parent().get_child(0)
		var region_rect:=Rect2i(region_header.get_global_rect().grow(1))
		await RenderingServer.frame_post_draw
		var sidebar_before_popup:=root.get_texture().get_image().get_region(region_rect)
		app._open_nation_management("Country");await settle()
		var country=app._nation_panel.bodies.Country.get_child(0)
		check("Legitimacy" in country.household_labels.ruler.text,"Household legitimacy visible "+map_id)
		if map_id!="japan_1400":
			var dynasties: OptionButton=country.find_child("DynastyPicker",true,false)
			var valid:=dynasties!=null and dynasties.item_count>0
			if valid:
				for index in dynasties.item_count:
					var raw: String=str(dynasties.get_item_metadata(index))
					valid=valid and dynasties.get_item_text(index)==app._realm_text.text(raw)
			check(valid,"Dynasty selector retains raw family key behind translated caption "+map_id)

		var court: Tree=country.find_child("CourtRoster",true,false)
		check(court!=null and court.get_column_title(7)=="Legitimacy","Legitimacy column for all court roles "+map_id)
		app._nation_dialog.hide();await settle()
		await RenderingServer.frame_post_draw
		var sidebar_after_popup:=root.get_texture().get_image().get_region(region_rect)
		check(sidebar_before_popup.get_data()==sidebar_after_popup.get_data(),"Sidebar glyphs preserved after closing Country "+map_id)
		if not "--quick-ui" in OS.get_cmdline_user_args():
			# Shared curved names, cached geometry and independent before/after view.
			var overlay=app.world_map.overlay_layer
			app._choose_map_mode("Provinces");app.world_map.focus_province(capital,10.0);await settle()
			var current=overlay.static_labels
			var build_start:=Time.get_ticks_msec()
			while overlay._static_label_budget!=null and Time.get_ticks_msec()-build_start<180000:await process_frame
			check(overlay._static_label_budget==null and current.build_usec>0,"Static label build completes "+map_id)
			check(not current.provinces.is_empty() and not current.areas.is_empty(),"Nonempty province and area label geometry "+map_id)
			check(current.font==load("res://assets/fonts/Sekuya-Regular.ttf"),"Sekuya province/area font "+map_id)
			var curve: Array=current.curved_glyphs("Historical Province",20,15)
			check(curve.front().angle<0 and curve.back().angle>0,"Curved glyph placement "+map_id)
			var builds: int=current.builds
			app._choose_map_mode("Areas");await settle();await capture(map_id+"_areas_after")
			app._choose_map_mode("Provinces");await settle()
			check(current.builds==builds,"Name geometry retained across modes "+map_id)
			var script:=GDScript.new()
			script.source_code=FileAccess.get_file_as_string("res://tools/fixtures/straight_label_reference.gd")
			check(script.reload()==OK,"Independent previous label implementation loads")
			var previous=script.new();await previous.build(overlay)
			overlay.static_labels=previous;overlay.queue_redraw();await settle()
			await capture(map_id+"_labels_before")
			var header: Label=app._province_inspector._fields.region.get_parent().get_child(0)
			var header_rect:=Rect2i(header.get_global_rect().grow(1))
			var header_before:=root.get_texture().get_image().get_region(header_rect)
			var prior_ms:=await frame_sample(overlay)
			overlay.static_labels=current;overlay.queue_redraw();await settle()
			check(not current.drawn_records.is_empty(),"Actual curved province names drawn "+map_id)
			await capture(map_id+"_labels_after")
			var header_after:=root.get_texture().get_image().get_region(header_rect)
			check(header_before.get_data()==header_after.get_data(),"Sidebar text pixels stable across font atlas changes "+map_id)
			var now_ms:=await frame_sample(overlay)
			metrics[map_id]={"old_frame_median_ms":prior_ms,"curved_frame_median_ms":now_ms,"static_build_us":current.build_usec,"drawn_names":current.drawn_records.size(),"cached_builds":current.builds}
		var armies: Array=app.state.get("armies",[])
		for army: Dictionary in armies:
			if army.get("owner")==tag:
				app._select_army(str(army.id));await settle()
				var x: Button=app._army_sidebar.find_child("CloseSelection",true,false)
				check(x!=null and x.get_parent().name=="CornerControls","Army X mounted in sidebar corner "+map_id)
				await capture(map_id+"_army_sidebar");break
		close.pressed.emit();await settle()
		check(not app.sidebar.visible and not app._army_sidebar.visible,"Corner X clears selection "+map_id)
		print(map_id," focused shared UI checks complete")
	if not metrics.is_empty():
		var file:=FileAccess.open("res://reports/ui_v254/metrics.json",FileAccess.WRITE);file.store_string(JSON.stringify(metrics,"\t"));file.close()
	var editor_stub:=Control.new();editor_stub.name="MapEditor"
	var input:=OptionButton.new();input.add_item("JASH");editor_stub.add_child(input);app.add_child(editor_stub);await settle()
	check(input.get_item_text(0)=="JASH","Editor input identifiers remain untouched")
	editor_stub.queue_free();await settle()
	app.queue_free();await settle()
	print("UI V254 ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
