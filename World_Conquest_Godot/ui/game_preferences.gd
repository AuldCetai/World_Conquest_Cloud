extends RefCounted
## Local desktop preferences. Campaign rules and keyboard bindings have separate stores.
const DEFAULTS := {
	"language": "en", "window_mode": 0, "resolution": Vector2i(1400, 900), "vsync": true, "fps": 0,
	"master": 75.0, "music": 45.0, "effects": 65.0, "muted": false,
	"pan": 650, "zoom": 1.18, "show_country_names": true, "show_locations": true,
	"show_capitals": true, "show_armies": true, "show_borders": true, "show_preview": true,
	"japan_closeup": true, "japan_canopy": true, "japan_weather": true, "visual_effects": true,
	"dark_theme": true, "difficulty": "Normal", "autosave": 0
}
const LIMITS := {
	"master": [0.0, 100.0], "music": [0.0, 100.0], "effects": [0.0, 100.0],
	"pan": [250, 1400], "zoom": [1.05, 1.40]
}
const CHOICES := {
	"language": ["en","hu"], "window_mode": [0, 1, 2], "fps": [0, 30, 60, 90, 120, 144, 240],
	"difficulty": ["Easy", "Normal", "Hard"], "autosave": [0, 1, 3, 6, 12]
}
const SIZES := [
	Vector2i(960, 540), Vector2i(1024, 576), Vector2i(1024, 640), Vector2i(1152, 648),
	Vector2i(1280, 720), Vector2i(1280, 800), Vector2i(1366, 768), Vector2i(1400, 900),
	Vector2i(1440, 900), Vector2i(1536, 864), Vector2i(1600, 900), Vector2i(1680, 1050),
	Vector2i(1920, 1080), Vector2i(1920, 1200), Vector2i(2048, 1152), Vector2i(2560, 1440),
	Vector2i(2560, 1600), Vector2i(3440, 1440), Vector2i(3840, 2160)
]
const MODES := [Window.MODE_WINDOWED, Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]
const MAP_FLAGS := ["show_country_names", "show_locations", "show_capitals", "show_armies"]

var values: Dictionary = DEFAULTS.duplicate()
var _path := "user://preferences.cfg"
var _last_display := {}
var _saved_window := false
var _frame := Vector2i(16, 40)


func restore(path: String = "user://preferences.cfg") -> void:
	_path = path
	var stored := {}
	var file := ConfigFile.new()
	if file.load(path) == OK and file.has_section("settings"):
		for key: String in DEFAULTS:
			if file.has_section_key("settings", key):
				stored[key] = file.get_value("settings", key)
	_saved_window = stored.get("resolution") is Vector2i
	values = normalize(stored)


func save() -> Error:
	var file := ConfigFile.new()
	values = normalize(values)
	for key: String in DEFAULTS:
		file.set_value("settings", key, values[key])
	var error := _write(file)
	if error == OK: _saved_window = true
	return error


func save_closeup(active: bool) -> Error:
	return _save_map_toggle("japan_closeup", active)


func save_weather(active: bool) -> Error:
	return _save_map_toggle("japan_weather", active)


func _save_map_toggle(key: String, active: bool) -> Error:
	# Live map controls must not persist session settings or a first-launch window size.
	values[key] = active
	var file := ConfigFile.new()
	if FileAccess.file_exists(_path):
		var error := file.load(_path)
		if error != OK: return error
	file.set_value("settings", key, active)
	return _write(file)


func _write(file: ConfigFile) -> Error:
	var temp := _path + ".tmp"
	var error := file.save(temp)
	if error != OK: return error
	return DirAccess.rename_absolute(temp, _path)


func normalize(options: Dictionary) -> Dictionary:
	var result := DEFAULTS.duplicate()
	for key: String in DEFAULTS:
		if not options.has(key): continue
		var candidate: Variant = options[key]
		if LIMITS.has(key):
			if not (candidate is int or candidate is float) or not is_finite(float(candidate)): continue
			var n := clampf(float(candidate), LIMITS[key][0], LIMITS[key][1])
			if DEFAULTS[key] is int:
				result[key] = roundi(n)
			else:
				result[key] = n
		elif typeof(candidate) == typeof(DEFAULTS[key]) and (not CHOICES.has(key) or candidate in CHOICES[key]):
			result[key] = candidate
	var sizes := resolutions()
	if result.resolution not in sizes:
		result.resolution = DEFAULTS.resolution if DEFAULTS.resolution in sizes else sizes.back()
	return result


func _work_area() -> Rect2i:
	if DisplayServer.get_name() == "headless": return Rect2i(0, 0, 1920, 1080)
	if DisplayServer.window_get_mode() == DisplayServer.WINDOW_MODE_WINDOWED:
		_frame = (DisplayServer.window_get_size_with_decorations() - DisplayServer.window_get_size()).max(Vector2i.ZERO)
	return DisplayServer.screen_get_usable_rect(DisplayServer.window_get_current_screen())


func resolutions() -> Array[Vector2i]:
	var area := _work_area()
	var available := (area.size - _frame).max(Vector2i.ONE)
	var output: Array[Vector2i] = []
	for preset: Vector2i in SIZES:
		if preset.x <= available.x and preset.y <= available.y: output.append(preset)
	if output.is_empty(): output.append(available)
	return output


func apply(host: Control, options: Dictionary, display: bool = true) -> void:
	values = normalize(values.merged(options, true))
	preload("res://ui/localization.gd").set_language(values.language)
	if host.get("_realm_text")!=null:host._realm_text.language_changed()
	var label_map=host.get("world_map")
	if is_instance_valid(label_map) and is_instance_valid(label_map.overlay_layer):label_map.overlay_layer.refresh_label_language()
	if display:
		Engine.max_fps = values.fps
		if DisplayServer.get_name() != "headless" and host.is_inside_tree():
			_apply_window(host.get_tree().root)
	# Audio changes shouldn't rebuild the map or resize an already open window.
	var audio = host.get("_title_audio")
	if is_instance_valid(audio):
		audio.set_levels(values.master, values.music, values.effects, values.muted)
	if host.dark_theme != values.dark_theme:
		host.dark_theme = values.dark_theme
		host._apply_theme()
	host._difficulty = values.difficulty
	var map = host.get("world_map")
	if not is_instance_valid(map): return
	map.keyboard_pan_speed = float(values.pan)
	map.wheel_zoom_factor = values.zoom
	map.set_visual_effects_enabled(values.visual_effects)
	map.set_closeup(values.japan_closeup)
	map.set_japan_canopy(values.japan_canopy)
	if map.has_method("set_weather_enabled"):
		map.set_weather_enabled(values.japan_weather)
	if map.show_preview != values.show_preview: map.show_preview = values.show_preview
	var flags := {}
	for key: String in MAP_FLAGS:
		if map.get(key) != values[key]: flags[key] = values[key]
	if is_instance_valid(map.border_layer):
		var preferred: bool = map.preferred_borders() if map.has_method("preferred_borders") else map.border_layer.visible
		if preferred != values.show_borders:
			flags.show_borders = values.show_borders
	if not flags.is_empty(): map.set_display_options(flags)


func _apply_window(window: Window) -> void:
	var first := _last_display.is_empty()
	var mode_changed: bool = not first and _last_display.window_mode != values.window_mode
	var resize: bool = _saved_window if first else _last_display.resolution != values.resolution
	# A fresh install keeps the platform's initial size unless its title bar
	# or buttons would be unreachable on a small laptop display.
	if first and window.mode == Window.MODE_WINDOWED:
		var usable := _work_area().size - _frame
		resize = resize or window.size.x > usable.x or window.size.y > usable.y
	var desired: Window.Mode = MODES[values.window_mode]
	if desired != Window.MODE_WINDOWED:
		if (first or mode_changed) and window.mode != desired:
			window.mode = desired
	elif mode_changed or resize or (first and window.mode in [Window.MODE_FULLSCREEN, Window.MODE_EXCLUSIVE_FULLSCREEN]):
		# Preserve maximized windows when restoring settings. Changing the
		# window size explicitly is the only reason to unmaximize.
		if window.mode != Window.MODE_MAXIMIZED or (not first and resize):
			if window.mode != Window.MODE_WINDOWED: window.mode = Window.MODE_WINDOWED
			var area := _work_area()
			var target: Vector2i = values.resolution.min((area.size - _frame).max(Vector2i.ONE))
			if window.size != target or mode_changed:
				window.size = target
				var inset := window.position - DisplayServer.window_get_position_with_decorations()
				window.position = area.position + (area.size - target - _frame) / 2 + inset
	if first or mode_changed or _last_display.vsync != values.vsync:
		DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_ENABLED if values.vsync else DisplayServer.VSYNC_DISABLED)
	_last_display = {"window_mode": values.window_mode, "resolution": values.resolution, "vsync": values.vsync}
