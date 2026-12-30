extends RefCounted
## Keep native save text byte-for-byte. In particular Godot must not round
## 64-bit RNG states by decoding and re-encoding campaign data.
const INDEX := ".wc-history-v1.json"
const FORMAT := "world-conquest-godot-1"
const AUTO_COUNT := 3
var folder := "user://campaigns"


func directory() -> String:
	var path := ProjectSettings.globalize_path(folder).simplify_path()
	if folder.is_empty() or not path.is_absolute_path(): return ""
	if DirAccess.make_dir_recursive_absolute(path) != OK: return ""
	return path


func _campaign_path(path: String) -> String:
	if path.get_extension().to_lower() != "wcport" or not path.is_absolute_path(): return ""
	return ProjectSettings.globalize_path(path).simplify_path()


func _history(home: String) -> Dictionary:
	var path := home.path_join(INDEX)
	if not FileAccess.file_exists(path): return {}
	var file := FileAccess.open(path,FileAccess.READ)
	if file == null or file.get_length() > 65536: return {}
	var json := JSON.new()
	if json.parse(file.get_as_text()) != OK or not json.data is Dictionary: return {}
	return json.data


func recent() -> String:
	var home := directory()
	if home.is_empty(): return ""
	var list: Variant = _history(home).get("recent",[])
	if list is Array:
		for entry: Variant in list:
			if not entry is String: continue
			var path := _campaign_path(entry)
			if not path.is_empty() and FileAccess.file_exists(path): return path
	return ""


func _record(home: String, path: String, automatic: bool, manual: bool = false) -> Error:
	var history := _history(home)
	var paths := [path]
	var previous: Variant = history.get("recent",[])
	if previous is Array:
		for item: Variant in previous:
			if item is String and item != path and paths.size() < 12:
				paths.append(item)
	history.recent = paths
	var slots: Dictionary = history.slots if history.get("slots") is Dictionary else {}
	if manual and home.nocasecmp_to(path.get_base_dir()) == 0:
		# Even manual saves named like automatic ones must not be rotated.
		for i in range(1,AUTO_COUNT+1):
			var slot := "Autosave %d.wcport" % i
			if slot.nocasecmp_to(path.get_file()) == 0: slots.erase(slot)
	if automatic:
		# Timestamps can be identical for several saves made at high speed.
		history.sequence = int(history.get("sequence",0)) + 1
		slots[path.get_file()] = {"sequence":history.sequence,"digest":FileAccess.get_sha256(path)}
	history.slots = slots
	return _replace(home.path_join(INDEX),JSON.stringify(history))


func remember(path: String) -> void:
	var home := directory()
	var target := _campaign_path(path)
	if not home.is_empty() and not target.is_empty() and FileAccess.file_exists(target):
		_record(home,target,false)


func _valid_save(raw: String) -> bool:
	# The trusted C++ encoder emits compact, sorted keys. Large campaigns
	# need only a status/envelope check, not a second in-memory world.
	if raw.begins_with('{"format":"world-conquest-godot-1","ok":true,"state":{') and raw.ends_with("}}"):
		return true
	var parsed := JSON.new()
	if parsed.parse(raw) != OK or not parsed.data is Dictionary: return false
	var save: Dictionary = parsed.data
	return save.get("ok") == true and save.get("format") == FORMAT and save.get("state") is Dictionary


func write(path: String, raw: String) -> Error:
	var ironman_destination := ironman_path(raw)
	if not ironman_destination.is_empty(): path = ironman_destination
	var target := _campaign_path(path)
	if target.is_empty(): return ERR_INVALID_PARAMETER
	if not _valid_save(raw): return ERR_INVALID_DATA
	var home := directory()
	var err := _replace(target,raw)
	if err != OK: return err
	if not home.is_empty(): _record(home,target,false,true)
	return OK


func autosave(raw: String) -> Error:
	var ironman_destination := ironman_path(raw)
	if not ironman_destination.is_empty(): return write(ironman_destination,raw)
	if not _valid_save(raw): return ERR_INVALID_DATA
	var home := directory()
	if home.is_empty(): return ERR_CANT_CREATE
	var history := _history(home)
	var slots: Dictionary = history.slots if history.get("slots") is Dictionary else {}
	var destination := ""
	var oldest := 0
	for i in range(1,AUTO_COUNT+1):
		var name := "Autosave %d.wcport" % i
		var candidate := home.path_join(name)
		if DirAccess.dir_exists_absolute(candidate): continue
		if not FileAccess.file_exists(candidate):
			destination = candidate
			break
		var slot: Variant = slots.get(name)
		if not slot is Dictionary: continue
		var seq := int(slot.get("sequence",0))
		if seq <= 0 or (oldest > 0 and seq >= oldest): continue
		# A manually copied file may have replaced one of our old slots.
		var digest := str(slot.get("digest",""))
		if digest.is_empty() or FileAccess.get_sha256(candidate) != digest: continue
		oldest = seq
		destination = candidate
	if destination.is_empty(): return ERR_ALREADY_IN_USE
	var err := _replace(destination,raw)
	if err != OK: return err
	return _record(home,destination,true)


func _replace(path: String, raw: String) -> Error:
	# A fresh sibling stays on the same volume for the final rename.
	# Never truncate a conventional sibling such as path + ".tmp" or ".bak".
	if DirAccess.dir_exists_absolute(path): return ERR_FILE_BAD_PATH
	var suffix := Crypto.new().generate_random_bytes(12).hex_encode()
	if suffix.is_empty(): return ERR_CANT_CREATE
	var scratch := path.get_base_dir().path_join(".wc-" + suffix)
	var temporary := scratch + ".tmp"
	var backup := scratch + ".bak"
	if FileAccess.file_exists(temporary) or FileAccess.file_exists(backup): return ERR_ALREADY_IN_USE
	var file := FileAccess.open(temporary,FileAccess.WRITE)
	if file == null: return FileAccess.get_open_error()
	var stored := file.store_string(raw)
	file.flush()
	var err := file.get_error()
	file.close()
	if not stored or err != OK:
		DirAccess.remove_absolute(temporary)
		return ERR_FILE_CANT_WRITE
	# Some Windows rename implementations unlink an existing destination
	# before moving the temporary file. Keep a recovery copy for that case.
	var protect := OS.get_name() == "Windows" and FileAccess.file_exists(path)
	if protect:
		err = DirAccess.copy_absolute(path,backup)
		if err != OK:
			DirAccess.remove_absolute(temporary)
			if FileAccess.file_exists(backup): DirAccess.remove_absolute(backup)
			return err
	err = DirAccess.rename_absolute(temporary,path)
	if err != OK:
		DirAccess.remove_absolute(temporary)
		if protect and not FileAccess.file_exists(path):
			DirAccess.rename_absolute(backup,path)
			return err
	if protect: DirAccess.remove_absolute(backup)
	return err

func ironman_path(raw: String) -> String:
	var parsed=JSON.parse_string(raw)
	if not parsed is Dictionary: return ""
	var campaign: Dictionary=parsed.get("state",{})
	if not campaign.get("campaign_options",{}).get("ironman",false):return ""
	var id:=str(campaign.get("ironman_id","ironman-legacy"))
	if not id.is_valid_filename():return ""
	return directory().path_join(id+".wcport")
