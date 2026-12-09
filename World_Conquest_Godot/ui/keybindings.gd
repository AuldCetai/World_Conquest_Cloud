extends RefCounted
## User controls are separate from campaign saves and native simulation rules.
const FILE := "user://keybindings.cfg"
const DEFAULTS := {"pause": KEY_SPACE, "menu": KEY_F1, "mapmodes": KEY_F2,
	"fit": KEY_R, "stop": KEY_S | KEY_MASK_SHIFT, "deselect": KEY_ESCAPE,
	"pan_left": KEY_A, "pan_right": KEY_D, "pan_up": KEY_W, "pan_down": KEY_S}
const TITLES := {"pause": "Pause / resume", "menu": "Game menu", "mapmodes": "Mapmodes menu",
	"fit": "Fit map", "stop": "Stop movement", "deselect": "Clear selection",
	"pan_left": "Pan left", "pan_right": "Pan right", "pan_up": "Pan up", "pan_down": "Pan down"}

static func event_for(code: int) -> InputEventKey:
	var key := InputEventKey.new()
	key.physical_keycode = code & KEY_CODE_MASK
	key.shift_pressed = bool(code & KEY_MASK_SHIFT)
	key.ctrl_pressed = bool(code & KEY_MASK_CTRL)
	key.alt_pressed = bool(code & KEY_MASK_ALT)
	key.meta_pressed = bool(code & KEY_MASK_META)
	return key

static func code_for(event: InputEventKey) -> int:
	var code := int(event.physical_keycode if event.physical_keycode else event.keycode)
	if event.shift_pressed: code |= KEY_MASK_SHIFT
	if event.ctrl_pressed: code |= KEY_MASK_CTRL
	if event.alt_pressed: code |= KEY_MASK_ALT
	if event.meta_pressed: code |= KEY_MASK_META
	return code

static func install(path: String = FILE) -> void:
	var config := ConfigFile.new()
	config.load(path)
	var used: Dictionary = {}
	# Validate the complete saved set before applying, avoiding partial conflicts.
	var codes: Dictionary = {}
	for action: String in DEFAULTS:
		var value: Variant = config.get_value("keys", action, DEFAULTS[action])
		if not value is int or (int(value) & KEY_CODE_MASK) in [0, KEY_SHIFT, KEY_CTRL, KEY_ALT, KEY_META] or used.has(value) or (action.begins_with("pan_") and (int(value) & KEY_MODIFIER_MASK) != 0):
			codes.clear()
			break
		used[value] = true
		codes[action] = value
	if codes.is_empty(): codes = DEFAULTS.duplicate()
	for action: String in DEFAULTS:
		var name := "wc_" + action
		if not InputMap.has_action(name): InputMap.add_action(name)
		InputMap.action_erase_events(name)
		InputMap.action_add_event(name, event_for(codes[action]))

static func code(action: String) -> int:
	if not InputMap.has_action("wc_" + action): return DEFAULTS[action]
	return code_for(InputMap.action_get_events("wc_" + action)[0])

static func caption(action: String) -> String:
	return OS.get_keycode_string(code(action))

static func matches(event: InputEventKey, action: String) -> bool:
	return event.pressed and not event.echo and code_for(event) == code(action)

static func assign(action: String, event: InputEventKey, path: String = FILE) -> String:
	var value := code_for(event)
	if not DEFAULTS.has(action) or (value & KEY_CODE_MASK) in [0, KEY_SHIFT, KEY_CTRL, KEY_ALT, KEY_META]:
		return "Choose a key, optionally with modifiers."
	if action.begins_with("pan_") and (value & KEY_MODIFIER_MASK) != 0:
		return "Camera panning requires an unmodified key."
	for other: String in DEFAULTS:
		if other != action and code(other) == value: return "Already assigned to " + TITLES[other] + "."
	var config := ConfigFile.new()
	for item: String in DEFAULTS: config.set_value("keys", item, value if item == action else code(item))
	var result := config.save(path)
	if result != OK: return "Could not save bindings: " + error_string(result)
	install(path)
	return ""

static func reset(path: String = FILE) -> Error:
	var config := ConfigFile.new()
	for action: String in DEFAULTS: config.set_value("keys", action, DEFAULTS[action])
	var result := config.save(path)
	if result == OK: install(path)
	return result
