extends SceneTree
const Locale=preload("res://ui/localization.gd")
var failures:=0
var checks:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.mode=Window.MODE_WINDOWED;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 12:await process_frame
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JASH"),"Current full map starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	await app._act("developer_option",{"option":"reveal_map","enabled":true})
	for i in 20:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();app._clear_selection()
	var overlay=app.world_map.overlay_layer
	app._preferences.apply(app,{"language":"en"},false)
	for i in 4:await process_frame
	var chosen:=""
	for id: String in overlay.data.province_ids:
		var source: String=overlay.data.provinces[id].get("name",id)
		if source!=Locale.english_text(source) and not overlay.data.is_water(id):chosen=id;break
	check(not chosen.is_empty(),"Current map contains a naturally accented name")
	var source: String=overlay.data.provinces[chosen].name
	var label=Label.new();label.text=source;app.add_child(label)
	for i in 4:await process_frame
	check(label.text==Locale.english_text(source),"Live global UI displays ASCII letters")
	var old_labels=overlay.static_labels
	app._preferences.apply(app,{"language":"en"},false)
	check(overlay.static_labels==old_labels,"Same-language refresh preserves static label cache")
	app._preferences.apply(app,{"language":"hu"},false)
	for i in 4:await process_frame
	check(label.text==source,"Live Hungarian switch restores authored name")
	check(overlay.static_labels!=old_labels,"True language switch invalidates static label metrics")
	old_labels=overlay.static_labels
	app._preferences.apply(app,{"language":"en"},false)
	for i in 4:await process_frame
	check(label.text==Locale.english_text(source),"Live English switch retranscribes source")
	check(overlay.static_labels!=old_labels,"Reverse switch refreshes metrics once")
	check(overlay.data.provinces[chosen].name==source,"Campaign names are never mutated")
	# Build actual province/Area records using the retained label system.
	await overlay.static_labels.build(overlay)
	var matched:=false
	var province_errors:=0
	for record: Dictionary in overlay.static_labels.provinces:
		if record.text!=Locale.english_text(record.text):province_errors+=1
		if record.text==Locale.english_text(source):matched=true
	check(province_errors==0,"All cached province labels have English letters")
	check(matched,"Naturally accented province reaches cached English label")
	var non_ascii_areas:=0
	for record: Dictionary in overlay.static_labels.areas:
		if record.text!=Locale.english_text(record.text):non_ascii_areas+=1
	check(non_ascii_areas==0,"All cached Area labels have English letters")
	var country_errors:=0
	for record: Dictionary in overlay._country_cache.values():
		if record.has("text") and record.text!=Locale.english_text(record.text):country_errors+=1
	check(country_errors==0,"All cached country labels have English letters")
	print("English live UI: %d checks, %d failures; province labels %d; Area labels %d" % [checks,failures,overlay.static_labels.provinces.size(),overlay.static_labels.areas.size()])
	quit(1 if failures else 0)
