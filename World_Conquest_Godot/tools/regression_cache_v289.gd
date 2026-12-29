extends SceneTree
const Validator = preload("res://map/scenery_cache_validator.gd")
const MapData = preload("res://map/map_data.gd")
const SOURCE := "res://data/scenarios/japan_1400/campaign_frontier.json"
const POLYGONS := "res://data/scenarios/japan_1400/polygons_current.json"
const TEMP := "res://data/cache_probe_v289/"
var checks := 0
var failures := 0
var launch_count := 0

class FixtureChecker extends "res://map/scenery_cache_validator.gd":
	var fixture := "user://scenery_fixture_v289.json"
	func validate_files(_manifest_path: String = MANIFEST) -> Array[String]:
		return super.validate_files(fixture)

func check(ok: bool, message: String) -> void:
	checks += 1
	if ok: print("PASS ",message)
	else: failures += 1; printerr("FAIL ",message)
func put(path: String, text: String) -> void:
	var file := FileAccess.open(path, FileAccess.WRITE)
	file.store_string(text); file.close()
func hash_text(text: String) -> String:
	return text.sha256_text()
func check_terminal_eol() -> void:
	var validator := Validator.new()
	var path := "res://data/regions/ryukyu/scenery.json"
	var text := FileAccess.get_file_as_bytes(path).get_string_from_utf8()
	var body := text.trim_suffix("\n").trim_suffix("\r")
	check(validator.matches_hash(path, hash_text(body+"\n")) and validator.matches_hash(path, hash_text(body+"\r\n")), "Known JSON accepts LF and CRLF at EOF")
	check(validator.file_hash(path) == FileAccess.get_sha256(path), "Raw dependency identity stays byte-exact")
	check(not validator.matches_hash(path, hash_text(body)) and not validator.matches_hash(path, hash_text(body+"\n\n")), "Missing and additional final newlines are rejected")
	check(not validator.matches_hash(path, hash_text(body+" \n")), "Changed JSON content is rejected")
	for name: String in ["other.json", "other.bin"]:
		put(TEMP+name,"{}\r\n")
		check(not validator.matches_hash(TEMP+name,hash_text("{}\n")), name+" requires exact bytes")
		DirAccess.remove_absolute(TEMP+name)
func _initialize() -> void:
	root.gui_embed_subwindows = true
	root.size = Vector2i(1400,900)
	run.call_deferred()
func run() -> void:
	if DirAccess.dir_exists_absolute(TEMP):
		printerr("Fixture directory already exists; refusing to overwrite it."); quit(1); return
	DirAccess.make_dir_recursive_absolute(TEMP)
	check_terminal_eol()
	put(TEMP+"source.txt","AAAA"); put(TEMP+"output.txt","BBBB")
	put(TEMP+"authored.json",JSON.stringify({"region_modules":[]}))
	var fixture := {"schema":1,"map_id":"japan_1400","authored_map":TEMP+"authored.json","groups":{}}
	for name: String in Validator.GROUPS:
		fixture.groups[name] = {"inputs":{"data/cache_probe_v289/source.txt":hash_text("AAAA")},
			"outputs":{"data/cache_probe_v289/output.txt":hash_text("BBBB")},"repair":"Rebuild the fixture."}
	put("user://scenery_fixture_v289.json",JSON.stringify(fixture))
	var probe := FixtureChecker.new()
	check(probe.validate_files().is_empty(),"Fresh dependency fixture passes")
	put(TEMP+"source.txt","CCCC")
	var stale: Array[String] = probe.validate_files()
	check(stale.size()==5 and stale[0].contains("inputs changed or missing"),"Same-size edit invalidates every dependent group")
	check(stale[0].contains("Rebuild the fixture"),"Preflight supplies repair instructions")
	var rejected := MapData.new()
	rejected.scenery_check = probe
	check(not rejected.load_files(SOURCE,POLYGONS,false),"Map loader rejects stale dependencies")
	check(rejected.province_ids.is_empty(),"Rejected load does not allocate province geometry")
	put(TEMP+"source.txt","AAAA")
	DirAccess.remove_absolute(TEMP+"output.txt")
	check(probe.validate_files()[0].contains("outputs changed or missing"),"Missing output is reported")
	put(TEMP+"output.txt","BBBB")
	check(probe.validate_files().is_empty(),"Restoring matching bytes clears the warning")
	fixture.groups.erase("japan_harbors")
	put("user://scenery_fixture_v289.json",JSON.stringify(fixture))
	check(probe.validate_files()[0].contains("Missing scenery dependency group"),"Incomplete dependency coverage is rejected")
	for name: String in Validator.GROUPS:
		if not fixture.groups.has(name): fixture.groups[name] = {"inputs":{"data/cache_probe_v289/source.txt":hash_text("AAAA")}, "outputs":{"data/cache_probe_v289/output.txt":hash_text("BBBB")}}
	put("user://scenery_fixture_v289.json",JSON.stringify(fixture))
	put(TEMP+"authored.json",JSON.stringify({"region_modules":[{"geometry":"res://data/cache_probe_v289/geometry.json"}]}))
	check(probe.validate_files()[0].contains("regional dependency coverage changed"),"New region cannot escape cache dependency coverage")
	put(TEMP+"authored.json",JSON.stringify({"region_modules":[]}))
	var real := Validator.new()
	check(real.validate_files().is_empty(),"Current production caches pass")
	var preload_probe = preload("res://map/world_map_preload.gd").new()
	preload_probe._map_path=SOURCE;preload_probe._polygon_path=POLYGONS
	preload_probe._modified_at=FileAccess.get_modified_time(SOURCE)
	preload_probe._scenery_manifest_sha="previous-generation"
	var entry:={"id":"japan_1400","map":SOURCE,"polygons":POLYGONS}
	check(not preload_probe.matches(entry),"Changed cache generation invalidates warmed map")
	preload_probe._scenery_manifest_sha=FileAccess.get_sha256(Validator.MANIFEST)
	check(preload_probe.matches(entry),"Unchanged cache generation can reuse warmed map")
	preload_probe.free()
	var authored: Dictionary = real.authored_document()
	var changed: Dictionary = authored.duplicate(true)
	var id: String = ""
	for pid: String in changed.provinces:
		if not changed.provinces[pid].get("water",false) and not changed.provinces[pid].get("impassable",false): id=pid;break
	changed.provinces[id].owner="Neutral"
	changed.provinces[id].urban=int(changed.provinces[id].get("urban",0))+100
	changed.provinces[id].name="A private display name"
	check(Validator.configuration_issues(changed,authored).is_empty(),"Ownership/population/naming edits reuse scenery")
	changed.provinces[id].terrain="Mountains" if authored.provinces[id].terrain!="Mountains" else "Plains"
	check(not Validator.configuration_issues(changed,authored).is_empty(),"Terrain edit requires scenery rebuild")
	changed=authored.duplicate(true)
	changed.provinces[id].market="PRIVATE_TEST_MARKET"
	check(not Validator.configuration_issues(changed,authored).is_empty(),"Market edit invalidates trade scenery")
	# Actual editor workflow, under the headless renderer: no drawing-performance claim.
	var editor = preload("res://editor/map_editor.gd").new()
	root.add_child(editor)
	await process_frame
	check(editor.open_scenario(SOURCE,POLYGONS),"Editor opens the maintained campaign")
	check(editor.scenery_issues.is_empty() and editor.scenery_notice.visible,"Editor shows ready cache status")
	var original: Dictionary=editor.document.provinces[id].duplicate(true)
	var result: Array=editor.apply_changes(id,{"terrain":"Mountains" if original.terrain!="Mountains" else "Plains"})
	check(result.is_empty() and not editor.scenery_issues.is_empty(),"Applying terrain edit immediately updates cache status")
	check(editor.play_button.disabled,"Play is disabled while private scenery is stale")
	editor.undo()
	check(editor.scenery_issues.is_empty() and not editor.play_button.disabled,"Undo restores cache readiness")
	editor.redo()
	check(not editor.scenery_issues.is_empty(),"Redo restores the warning")
	editor.launch_configuration_requested.connect(func(_map:String,_polygons:String):launch_count+=1)
	check(editor.save_configuration_to("user://private_scenery_v289.json","Cache validation fixture"),"Stale private edits can be saved for later repair")
	var saved: Dictionary=JSON.parse_string(FileAccess.get_file_as_string("user://private_scenery_v289.json"))
	check(not saved.configuration.scenery_cache.ready,"Private save includes honest cache readiness")
	var private_map := MapData.new()
	check(not private_map.load_files("user://private_scenery_v289.json",POLYGONS,false),"Direct load cannot bypass private scenery validation")

	editor.play_saved()
	check(launch_count==0 and editor.last_error.contains("rebuilt"),"Programmatic play cannot bypass the stale-cache guard")
	editor.undo()
	result=editor.apply_changes(id,{"urban":int(original.get("urban",0))+100})
	check(result.is_empty() and editor.scenery_issues.is_empty(),"Gameplay-only editor edit remains playable")
	editor._scenery_file_issues.assign(["Known stale output"])
	editor._validate_scenery()
	check(editor.scenery_issues.has("Known stale output"),"Known file failures survive later metadata edits")
	editor._scenery_file_issues.clear()
	editor._validate_scenery()
	check(editor.scenery_issues.is_empty(),"Successful file recheck can clear persistent warnings")
	var metrics:={"files_hashed":real.checked_files,"standalone_preflight_ms":float(real.check_us)/1000.,"editor_validation_checkpoint_ms":float(editor.map_view.data.scenery_check.check_us)/1000.,"scope":"Headless dependency/editor correctness, no render or turn performance acceptance."}
	put("res://reports/v289_cache_metrics.json",JSON.stringify(metrics,"  "))
	editor.queue_free(); await process_frame
	for file: String in [TEMP+"source.txt",TEMP+"output.txt",TEMP+"authored.json","user://scenery_fixture_v289.json","user://private_scenery_v289.json"]:
		DirAccess.remove_absolute(file)
	DirAccess.remove_absolute(TEMP)
	print("v289 cache/editor: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
