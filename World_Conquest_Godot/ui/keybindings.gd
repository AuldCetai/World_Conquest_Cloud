extends RefCounted
## User controls are separate from campaign saves and native simulation rules.
const FILE := "user://keybindings.cfg"
const DEFAULTS := {"pause": KEY_SPACE, "menu": KEY_F1, "mapmodes": KEY_F2,
	"fit": KEY_R, "stop": KEY_S | KEY_MASK_SHIFT, "deselect": KEY_ESCAPE,
	"pan_left": KEY_A, "pan_right": KEY_D, "pan_up": KEY_W, "pan_down": KEY_S}
const JAPAN_DEFAULTS := {"capital": KEY_F3, "army": KEY_F4, "build": KEY_F5,
	"recruit": KEY_F6, "finance": KEY_F7, "tech": KEY_F8, "clan": KEY_F9, "diplomacy": KEY_F11, "orders": KEY_O, "sea_chart": KEY_M}
const TITLES := {"pause": "Pause / resume", "menu": "Game menu", "mapmodes": "Mapmodes menu",
	"capital": "Capital", "army": "Next army", "build": "Buildings",
	"recruit": "Recruitment", "finance": "Finance", "tech": "Technology", "clan": "Dynasties", "diplomacy": "Diplomacy", "orders": "Orders", "sea_chart": "Sea chart",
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
	# Older custom bindings take priority over new shortcuts. Keep conflicts
	# unbound until explicitly changed without discarding the user's controls.
	for action: String in JAPAN_DEFAULTS:
		var value: Variant = config.get_value("keys", action, JAPAN_DEFAULTS[action])
		if not value is int or (int(value) & KEY_CODE_MASK) in [0, KEY_SHIFT, KEY_CTRL, KEY_ALT, KEY_META] or codes.values().has(value):
			value = 0
		codes[action] = value
	for action: String in codes:
		var name := "wc_" + action
		if not InputMap.has_action(name): InputMap.add_action(name)
		InputMap.action_erase_events(name)
		if codes[action] != 0: InputMap.action_add_event(name, event_for(codes[action]))

static func code(action: String) -> int:
	if not InputMap.has_action("wc_" + action): return DEFAULTS.get(action, JAPAN_DEFAULTS.get(action, 0))
	var events := InputMap.action_get_events("wc_" + action)
	return code_for(events[0]) if not events.is_empty() else 0

static func caption(action: String) -> String:
	var value := code(action)
	return OS.get_keycode_string(value) if value != 0 else "Unbound"

# Alternate number keys are shortcuts only when the user's bindings leave them free.
static func speed_level(event: InputEventKey) -> int:
	var key := code_for(event)
	var level := 0
	if key >= KEY_1 and key <= KEY_5:
		level = key - KEY_1 + 1
	elif key >= KEY_KP_1 and key <= KEY_KP_5:
		level = key - KEY_KP_1 + 1
	if level == 0 or is_bound(key):
		return 0
	return level

static func is_bound(key: int) -> bool:
	for action: String in TITLES:
		if key == code(action): return true
	return false

static func matches(event: InputEventKey, action: String) -> bool:
	return event.pressed and not event.echo and code_for(event) == code(action)

static func assign(action: String, event: InputEventKey, path: String = FILE, japan: bool = false) -> String:
	var actions := DEFAULTS.keys()
	if japan: actions.append_array(JAPAN_DEFAULTS.keys())
	var value := code_for(event)
	if not actions.has(action) or (value & KEY_CODE_MASK) in [0, KEY_SHIFT, KEY_CTRL, KEY_ALT, KEY_META]:
		return "Choose a key, optionally with modifiers."
	if action.begins_with("pan_") and (value & KEY_MODIFIER_MASK) != 0:
		return "Camera panning requires an unmodified key."
	for other: String in actions:
		if other != action and code(other) == value: return "Already assigned to " + TITLES[other] + "."
	var config := ConfigFile.new()
	config.load(path)
	for item: String in actions: config.set_value("keys", item, value if item == action else code(item))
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
