extends SceneTree
# --script res://tools/regression_japan_shiba.gd -- --smoke [--qa-output=ABS]
const EventPanel = preload("res://ui/japan_event_panel.gd")
const Native = preload("res://ui/native_campaign.gd")
const SOURCE := "res://data/events/japan_events_1400_1600.json"
var failures := 0
var checks := 0
var output := ""
var seen := {}
class Host extends Control:
	var choice := -1
	func _event_answer(index: int) -> void:
		choice = index

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, message: String) -> bool:
	checks+=1
	if not ok:
		printerr("FAIL ",message)
		failures+=1
	return ok

func scheduler(field: String, index: int, clan: String = "JASH") -> void:
	# Leave just one eligible story in an in-memory catalogue to reproduce
	# selection, save/reload and the native result independently of RNG.
	var source := Native.read_json(SOURCE)
	var forced: Dictionary
	for event: Dictionary in source.events:
		if event.get(field,-1)==index: forced=event
	source.events=[forced]
	source.selection_rules.monthly_gate_pct={"peace":100,"at_war":100,"stability_below_40":100}
	var rules := Native.rules()
	rules.country=clan
	rules.seed=235
	rules.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/map.json")
	rules.japan_events_json=JSON.stringify(source)
	var state:=Native.invoke("start",rules)
	if not check(state.get("ok",false),state.get("message","start")): return
	for i in 16:
		if not state.events.is_empty():
			if state.events[0].get("id","")==forced.id: break
			state=Native.invoke("event",{"option":0})
		else:
			state=Native.invoke("advance",{"days":31})
	if state.events.is_empty() or state.events[0].get(field,-1)!=index:
		var w: Dictionary = Native.invoke("save").state
		print("Unresolved ",forced.id," ",state.date," ",state.get("message","")," economy ",w.has("economy"))
		for battle in w.military.wars.values():
			if battle.get("active",false) and (battle.a==rules.country or battle.b==rules.country): print("War ",battle.a," ",battle.b)
		check(false, "ordinary scheduler delivers "+forced.id)
		return
	rules.save_json=Native.invoke_raw("save")
	var reloaded := Native.invoke("load",rules)
	check(reloaded.get("events",[])==state.events,"pending choice survives reload")
	var result:=Native.invoke("event",{"option":1})
	check(result.events[0].type=="jp_outcome" and result.events[0].get(field,-1)==index,"outcome illustration")
	Native.invoke("event",{"option":-1})

func run() -> void:
	root.content_scale_size=Vector2i(1280,720)
	root.size=root.content_scale_size
	var host:=Host.new()
	root.add_child(host)
	var source := Native.read_json(SOURCE)
	check(source.stats.events==232 and source.stats.options==464 and source.stats.category_counts.politics==10,"catalogue counts")
	var categories := {}
	for entry: Dictionary in source.categories: categories[entry.id]=entry.label_en
	for event: Dictionary in source.events:
		var field := "court_art" if event.has("court_art") else "shiba_art"
		if not event.has(field): continue
		var art:=int(event[field])
		var picture := ("Court-%02d" % (art+1)) if field == "court_art" and art<10 else ("Doge-%02d" % (art+1 if field == "shiba_art" else art+11))
		var options: Array=event.options.duplicate(true)
		for opt: Dictionary in options: opt.label=opt.label_en
		var story: Dictionary={"type":"jp_choice","category":event.category,"heading":categories[event.category],field:art,
			"title":event.title_en,"description":event.description_en,"options":options,"place":"Kobe" if event.scope=="province" else ""}
		var dialog:=AcceptDialog.new()
		host.add_child(dialog)
		EventPanel.populate(host,dialog,story)
		for i in 4: await process_frame
		var frame:=dialog.find_child("EventArt",true,false) as TextureRect
		if check(frame!=null and frame.texture is AtlasTexture,"image "+event.id):
			var tile:=frame.texture as AtlasTexture
			var key:=tile.atlas.resource_path+" "+str(tile.region)
			check(not seen.has(key),"unique portrait "+event.id)
			check(tile.region.size.x>600 and tile.region.size.y>400,"print quality "+event.id)
			seen[key]=true
		var scroll:=dialog.find_child("EventScroll",true,false) as ScrollContainer
		check(scroll.get_h_scroll_bar().max_value <= scroll.size.x+1,"full width "+event.id)
		if scroll.get_v_scroll_bar().visible: print("Vertical scrolling ",event.id," ",scroll.size,"/",scroll.get_v_scroll_bar().max_value)
		if not output.is_empty() and DisplayServer.get_name()!="headless":
			await RenderingServer.frame_post_draw
			check(dialog.get_texture().get_image().save_png(output.path_join(picture+".png"))==OK,"screenshot")
		for i in 2:
			var option:=dialog.find_child("Choice"+str(i),true,false) as Button
			if check(option!=null and not option.disabled,"choice "+event.id):
				option.pressed.emit()
				check(host.choice==i,"button callback")
		dialog.queue_free()
		await process_frame
	check(seen.size()==32,"all 32 paintings")
	scheduler("shiba_art", 4)
	scheduler("court_art", 1)
	scheduler("court_art", 10, "JSOU") # A peaceful island for the mint event.
	scheduler("court_art", 11)
	print("Shiba and politics events: %d checks, %d failures" % [checks,failures])
	quit(0 if failures==0 else 1)
