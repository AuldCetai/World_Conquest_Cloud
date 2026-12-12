extends SceneTree
## Run headless with --script res://tools/regression_campaign_files.gd -- --smoke.
## Every write is confined to a fresh, isolated directory.
const Files := preload("res://ui/campaign_files.gd")
var checks := 0
var failures := 0


func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",label)


func sample(day: int) -> String:
	return '{"format":"world-conquest-godot-1","ok":true,"state":{"day":%d,"rng":18446744073709551507,"name":"京"}}' % day


func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	var files := Files.new()
	files.folder = "user://test/campaign-files-" + Crypto.new().generate_random_bytes(8).hex_encode()
	var home := files.directory()
	if home.is_empty() or not home.is_absolute_path():
		printerr("Could not create isolated test directory.")
		quit(1)
		return
	check(files.recent().is_empty(),"No Continue for a fresh profile")
	var first := home.path_join("Test save.wcport")
	var second := files.folder.path_join("別名.WCPORT")
	check(files.write(first,sample(1)) == OK,"Manual save")
	check(files.recent() == first and FileAccess.get_file_as_string(first) == sample(1),"Preserves exact UTF-8 bytes and integer precision")
	check(files.write(first,'{"ok":false}') == ERR_INVALID_DATA,"Reject native failure")
	check(files.write(first,'{"ok":true}') == ERR_INVALID_DATA,"Reject wrong payload")
	check(files.write(first,'{') == ERR_INVALID_DATA,"Reject invalid JSON")
	check(FileAccess.get_file_as_string(first) == sample(1),"Failed writes leave original intact")
	check(files.write(first+".txt",sample(2)) != OK,"Reject unrelated extension")
	check(files.write(second,sample(2)) == OK,"Supports a user path with uppercase extension")
	files.remember(first)
	files.remember(home.path_join("missing.wcport"))
	var restarted := Files.new()
	restarted.folder = files.folder
	check(restarted.recent() == first,"Last loaded file survives restart")
	var other := first+".tmp"
	var sentinel := FileAccess.open(other,FileAccess.WRITE)
	sentinel.store_string("leave me alone")
	sentinel.close()
	check(files.write(first,sample(3)) == OK and FileAccess.get_file_as_string(first) == sample(3),"Replace manual save")
	check(FileAccess.get_file_as_string(other) == "leave me alone","Ordinary .tmp neighbor untouched")
	for n in range(1,5):
		check(files.autosave(sample(3+n)) == OK,"Autosave %d" % n)
	var auto1 := home.path_join("Autosave 1.wcport")
	var auto2 := home.path_join("Autosave 2.wcport")
	check(restarted.recent() == auto1 and FileAccess.get_file_as_string(auto1) == sample(7),"Oldest slot rotates first, even within one second")
	check(files.write(auto2,sample(8)) == OK,"Manual save with a reserved name")
	for n in range(9,12):
		check(files.autosave(sample(n)) == OK,"Rotate remaining autosave slots")
	check(FileAccess.get_file_as_string(auto2) == sample(8),"Manual contents never rotated")
	check(files.autosave('{"ok":false}') != OK,"Failed autosave rejected")
	files.remember(first)
	DirAccess.remove_absolute(first)
	check(restarted.recent() != first and FileAccess.file_exists(restarted.recent()),"Missing most-recent file skipped")
	print("Campaign files ", checks, " checks, ", failures, " failures")
	quit(0 if failures == 0 else 1)
