extends SceneTree
# Run with --script res://tools/regression_game_preferences.gd -- --smoke.
# Test settings only. Existing player preferences are never loaded or written.
const Preferences = preload("res://ui/game_preferences.gd")
var checks := 0
var failures := 0

class AudioSpy extends RefCounted:
	var received := []
	func set_levels(master, music, effects, muted) -> void:
		received = [master, music, effects, muted]

class MapSpy extends Node:
	var show_country_names := true
	var show_locations := true
	var show_capitals := true
	var show_armies := true
	var show_preview := true
	var japan_closeup := false
	var japan_canopy := false
	var border_layer := Node2D.new()
	var keyboard_pan_speed := 650.0
	var wheel_zoom_factor := 1.18
	var updates := 0
	func _init() -> void:
		add_child(border_layer)
	func set_japan_canopy(active: bool) -> void:
		japan_canopy = active
	func set_closeup(active: bool) -> void:
		japan_closeup = active
	func set_display_options(changes: Dictionary) -> void:
		updates += 1
		for key in changes:
			if key == "show_borders":
				border_layer.visible = changes[key]
			else:
				set(key, changes[key])

class Host extends Control:
	var _title_audio := AudioSpy.new()
	var world_map := MapSpy.new()
	var dark_theme := true
	var _difficulty := "Normal"
	var theme_calls := 0
	func _init() -> void:
		add_child(world_map)
	func _apply_theme() -> void:
		theme_calls += 1

func _initialize() -> void:
	if "--smoke" not in OS.get_cmdline_user_args():
		quit(2)
		return
	test.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ", label)

func test() -> void:
	var test_path := "user://qa-preferences-%s.cfg" % OS.get_process_id()
	var host := Host.new()
	root.add_child(host)
	var prefs := Preferences.new()
	prefs.restore(test_path)
	check(prefs.values == prefs.normalize({}), "missing file defaults")
	check(prefs.values.japan_closeup and prefs.normalize({"japan_closeup":0}).japan_closeup, "Japan detail defaults to on")
	var sizes := prefs.resolutions()
	var area := prefs._work_area()
	check(prefs.values.resolution in sizes, "default resolution supported")
	for size: Vector2i in sizes:
		check(size.x <= area.size.x and size.y <= area.size.y, "preset fits current screen")
	var bad := prefs.normalize({"fps": 37,"music": INF,"master": -4,"effects": 125,
		"pan": 10,"zoom": 2.8,"muted": "true","window_mode": 9,"difficulty": "None",
		"resolution": Vector2i(99999,99999),"autosave": -1,"unknown": true})
	check(bad.master == 0.0 and bad.effects == 100.0 and bad.music == Preferences.DEFAULTS.music, "volume ranges")
	check(bad.pan == 250 and bad.zoom == 1.4 and not bad.muted, "bounds and strict booleans")
	check(bad.fps == 0 and bad.autosave == 0 and bad.window_mode == 0, "enum checks")
	check(bad.resolution in sizes and bad.difficulty == "Normal" and not bad.has("unknown"), "ignore unknown values")
	var previous_fps := Engine.max_fps
	var before := root.size
	prefs.apply(host, prefs.values)
	check(host.world_map.japan_closeup, "Japan detail applied before map load")
	check(host.world_map.japan_canopy, "Detailed trees before map load")
	check(prefs.save_closeup(false)==OK, "First F10 change saves")
	var hotkey := Preferences.new()
	hotkey.restore(test_path)
	check(not hotkey.values.japan_closeup and not hotkey._saved_window, "F10 saves only map detail on first launch")
	if before.x <= area.size.x - prefs._frame.x and before.y <= area.size.y - prefs._frame.y:
		check(root.size == before, "first launch preserves the requested window size")
	elif DisplayServer.get_name() != "headless":
		check(root.size.x <= area.size.x and root.size.y <= area.size.y, "small displays start in bounds")
	before = root.size
	var custom := {"master": 52.0, "music": 35.0, "effects": 20.0, "muted": true,
		"pan": 915,"zoom": 1.23,"difficulty": "Hard","dark_theme": false,"show_preview": false,
		"show_country_names": false,"show_borders": false,"show_locations": false,"show_armies": false,
		"show_capitals": false,"fps": 90,"autosave": 6,"vsync": false,"resolution": sizes.front()}
	prefs.apply(host, custom, false)
	check(host._title_audio.received == [52.0,35.0,20.0,true], "live menu volume")
	check(not host.dark_theme and host._difficulty == "Hard" and host.theme_calls == 1, "theme and next campaign difficulty")
	check(root.size == before and Engine.max_fps == 0, "non-display preview keeps display state")
	check(host.world_map.keyboard_pan_speed == 915.0 and host.world_map.wheel_zoom_factor == 1.23, "camera settings")
	check(not host.world_map.show_preview and not host.world_map.border_layer.visible, "borders and hover setting")
	check(not host.world_map.japan_closeup, "Applying other options preserves the Japan detail toggle")
	check(not host.world_map.show_country_names and not host.world_map.show_locations and not host.world_map.show_armies and not host.world_map.show_capitals, "overlay settings")
	prefs.apply(host, prefs.values)
	await process_frame
	check(Engine.max_fps == 90, "frame limit")
	if DisplayServer.get_name() != "headless":
		check(root.size == sizes.front(), "window size applied after preview")
		root.size += Vector2i(10, 10)
		await process_frame
		var manually_adjusted := root.size
		prefs.apply(host, {"master": 55.0})
		check(root.size == manually_adjusted, "changing volume preserves manually resized window")
	check(host.world_map.updates == 1 and host.theme_calls == 1, "unrelated settings skip theme and overlay rebuilds")
	check(prefs.save() == OK, "first save")
	prefs.apply(host, {"music": 64.0}, false)
	check(prefs.save() == OK, "replace settings on second save")
	var restored := Preferences.new()
	restored.restore(test_path)
	check(restored.values == prefs.values and restored.values.music == 64.0, "second launch restores saved preferences")
	prefs.values.music = 10.0
	check(prefs.save_closeup(true)==OK, "F10 updates existing preferences")
	restored.restore(test_path)
	check(restored.values.japan_closeup and restored.values.music==64.0, "F10 leaves other saved preferences intact")
	check(Preferences.DEFAULTS.music == 45.0 and Preferences.DEFAULTS.difficulty == "Normal", "defaults unchanged")
	if FileAccess.file_exists(test_path): DirAccess.remove_absolute(test_path)
	Engine.max_fps = previous_fps
	print("Game preferences ", checks, " checks, ", failures, " failures")
	quit(1 if failures else 0)
