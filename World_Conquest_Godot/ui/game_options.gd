extends ColorRect
## Modal options. Changes stay local until Apply. Mixer changes are previewed live.
const Ink = preload("res://ui/title_style.gd")
const Prefs = preload("res://ui/game_preferences.gd")
const Keys = preload("res://ui/keybindings.gd")
const TABS := ["Display","Audio","Gameplay","Controls"]
var host: Control
var draft: Dictionary
var codes: Dictionary
var controls := {}
var _key_labels := {}
var _pages: Array[Control] = []
var _tabs: Array[Button] = []
var _selected := 0
var _notice: Label
var _rows: VBoxContainer
var _capture := ""
var _restore_focus: Control
var _confirming := false
var _old: Dictionary
var _countdown: Timer
var _remaining := 0
var _apply: Button
var _cancel: Button
var _defaults: Button
var _panel := PanelContainer.new()

func setup(parent: Control) -> void:
	host = parent
	name = "GameOptions"
	color = Color("#03100d94")
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_STOP
	theme = Ink.make()
	_restore_focus = get_viewport().gui_get_focus_owner()
	_old = host._preferences.values.duplicate()
	draft = _old.duplicate()
	for action: String in Keys.DEFAULTS.keys()+Keys.JAPAN_DEFAULTS.keys():
		codes[action]=Keys.code(action)
	var plate := Ink.plate("#0d201bfa","#bb995c",1,26)
	plate.shadow_size = 24
	plate.shadow_color = Color("#03080487")
	_panel.add_theme_stylebox_override("panel",plate)
	add_child(_panel)
	var main := VBoxContainer.new()
	main.add_theme_constant_override("separation",16)
	_panel.add_child(main)
	var title := HBoxContainer.new()
	main.add_child(title)
	Ink.label(title,"Options",38,Ink.IVORY,true).size_flags_horizontal = SIZE_EXPAND_FILL
	var close := _button(title,"×",_back)
	close.name = "CloseOptions"
	close.accessibility_name = "Close options"
	close.custom_minimum_size.x = 44
	var bar := HBoxContainer.new()
	main.add_child(bar)
	bar.add_theme_constant_override("separation",8)
	for i in TABS.size():
		var tab := _button(bar,TABS[i],_select.bind(i))
		tab.name = TABS[i]
		tab.size_flags_horizontal = SIZE_EXPAND_FILL
		_tabs.append(tab)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = SIZE_EXPAND_FILL
	scroll.follow_focus = true
	main.add_child(scroll)
	_rows = VBoxContainer.new()
	scroll.add_child(_rows)
	_rows.size_flags_horizontal = SIZE_EXPAND_FILL
	var footer := HBoxContainer.new()
	footer.add_theme_constant_override("separation",10)
	main.add_child(footer)
	_defaults = _button(footer,"Defaults",_reset)
	_notice = Ink.label(footer,"",15,Ink.MUTED)
	_notice.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_notice.size_flags_horizontal = SIZE_EXPAND_FILL
	_notice.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_cancel = _button(footer,"Cancel",_back)
	_apply = _button(footer,"Apply",_commit)
	_apply.add_theme_stylebox_override("normal",Ink.plate("#564222","#e6bd77",1,8))
	_countdown = Timer.new()
	_countdown.timeout.connect(_tick)
	add_child(_countdown)
	resized.connect(_layout)
	_layout()
	_build()
	_tabs[0].grab_focus()

func _layout() -> void:
	_panel.size = Vector2(minf(size.x-32,934),minf(size.y-28,736))
	_panel.position = ((size-_panel.size)*.5).round()

func _button(box: Container, title:String, action: Callable) -> Button:
	var b := Button.new()
	b.text = title
	b.custom_minimum_size = Vector2(115,42)
	b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	b.pressed.connect(func():
		if not _capture.is_empty(): _stop_capture()
		host._title_audio.play_confirm()
		action.call())
	box.add_child(b)
	return b

func _select(i: int) -> void:
	if _confirming: return
	_stop_capture()
	_selected = i
	_tabs[i].grab_focus()
	for index in _pages.size():
		_pages[index].visible = i == index
		_tabs[index].add_theme_stylebox_override("normal",Ink.plate("#354332","#e7c983",1,7) if i==index else Ink.plate("#142921","#586449",1,7))
		_tabs[index].add_theme_color_override("font_color",Ink.GOLD if i==index else Ink.MUTED)
	_notice.text = ""
	_rows.get_parent().scroll_vertical = 0

func _page() -> VBoxContainer:
	var page := VBoxContainer.new()
	page.add_theme_constant_override("separation",10)
	_rows.add_child(page)
	_pages.append(page)
	return page

func _row(page: Control, heading: String) -> HBoxContainer:
	var line := HBoxContainer.new()
	line.add_theme_constant_override("separation",16)
	line.custom_minimum_size.y = 42
	line.size_flags_horizontal = SIZE_EXPAND_FILL
	page.add_child(line)
	var label := Ink.label(line,heading)
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return line

func _pick(page: Control, key: String, heading: String, values: Array, labels: Array) -> void:
	var line := _row(page,heading)
	var b := OptionButton.new()
	b.name = key
	b.custom_minimum_size.x = 326
	b.accessibility_name = heading
	for i in values.size():
		b.add_item(str(labels[i]))
		if draft[key]==values[i]: b.select(i)
	b.item_selected.connect(func(i: int):
		draft[key] = values[i]
		host._title_audio.play_confirm()
		if key == "window_mode": controls.resolution.disabled = i != 0)
	line.add_child(b)
	controls[key] = b

func _toggle(page: Control, key: String, heading: String, hint := "") -> void:
	var line := _row(page,heading)
	var b := CheckButton.new()
	b.name = key
	b.accessibility_name = heading
	if not hint.is_empty():
		line.mouse_filter = MOUSE_FILTER_PASS
		line.tooltip_text = hint
		b.tooltip_text = hint
		b.accessibility_description = hint
	b.button_pressed = draft[key]
	b.text = "On" if b.button_pressed else "Off"
	b.custom_minimum_size.x=124
	b.toggled.connect(func(checked:bool):
		draft[key] = checked
		b.text = "On" if checked else "Off"
		if key == "muted": _levels()
		host._title_audio.play_confirm())
	line.add_child(b)
	controls[key]=b

func _levels() -> void:
	host._title_audio.set_levels(draft.master,draft.music,draft.effects,draft.muted)

func _map_preset(detailed: bool) -> void:
	# Only edit the pending map settings. Keep resolution and frame cap independent.
	draft.japan_closeup = detailed
	draft.japan_canopy = detailed
	controls.japan_closeup.set_pressed_no_signal(detailed)
	controls.japan_closeup.text = "On" if detailed else "Off"
	controls.japan_canopy.select(0 if detailed else 1)
	_mark_preset()

func _mark_preset() -> void:
	controls.performance.set_pressed_no_signal(not draft.japan_closeup and not draft.japan_canopy)
	controls.detailed.set_pressed_no_signal(draft.japan_closeup and draft.japan_canopy)

func _slider(page: Control,key: String, heading: String, increment: float) -> void:
	var line := _row(page,heading)
	var slider := HSlider.new()
	slider.name = key
	slider.accessibility_name = heading
	slider.custom_minimum_size.x=345
	slider.size_flags_vertical = SIZE_SHRINK_CENTER
	slider.min_value = Prefs.LIMITS[key][0]
	slider.max_value = Prefs.LIMITS[key][1]
	slider.step = increment
	slider.value = draft[key]
	for kind: String in ["slider","grabber_area","grabber_area_highlight"]:
		var ink := Ink.plate("#30433b" if kind=="slider" else "#e5b369","#00000000",0,3)
		slider.add_theme_stylebox_override(kind,ink)
	line.add_child(slider)
	controls[key] = slider
	var readout := Ink.label(line,"",18,Ink.GOLD)
	readout.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	readout.custom_minimum_size.x=84
	var show_number := func(n: float):
		readout.text = str(int(n))+" px/s" if key=="pan" else "%d%%" % roundi((n-1)*100 if key=="zoom" else n)
	show_number.call(slider.value)
	slider.value_changed.connect(func(n: float):
		draft[key] = n
		show_number.call(n)
		if key in ["effects","master","music"]: _levels())
	if key in ["effects","master"]: slider.drag_ended.connect(func(_changed:bool): host._title_audio.play_confirm())

func _build() -> void:
	for child in _rows.get_children():
		_rows.remove_child(child)
		child.queue_free()
	_pages.clear()
	controls.clear()
	_key_labels.clear()
	var display := _page()
	_pick(display,"language","Language",["en","hu"],["English","Hungarian"])
	controls.language.tooltip_text="This setting changes interface text. Historical names remain unchanged."
	_pick(display,"window_mode","Display mode",[0,1,2],["Windowed","Borderless fullscreen","Exclusive fullscreen"])
	var sizes: Array = host._preferences.resolutions()
	_pick(display,"resolution","Window size",sizes,sizes.map(func(s:Vector2i):return "%d × %d" % [s.x,s.y]))
	controls.resolution.disabled = draft.window_mode != 0
	_pick(display,"fps","Frame limit",Prefs.CHOICES.fps,["Unlimited","30 FPS","60 FPS","90 FPS","120 FPS","144 FPS","240 FPS"])
	_toggle(display,"vsync","Vertical sync")
	var presets := _row(display, "Japan map preset")
	var performance := _button(presets, "Performance", _map_preset.bind(false))
	var detailed := _button(presets, "Detailed", _map_preset.bind(true))
	for b in [performance,detailed]:
		b.toggle_mode = true
		b.custom_minimum_size.x = 155
	performance.tooltip_text = "Use classic trees and skip extra close-up scenery to reduce graphics memory use."
	detailed.tooltip_text = "Show detailed trees and extra scenery when zoomed in."
	controls.performance = performance
	controls.detailed = detailed
	var detail_hint := "Adds rice fields, trees and detail to towns and army markers when you zoom in on Japan."
	if KEY_F10 not in codes.values():
		detail_hint += "\nPress F10 on the Japan map to switch this setting."
	_toggle(display,"japan_closeup","Close-up detail (Japan)",detail_hint)
	_pick(display,"japan_canopy","Trees (Japan)",[true,false],["Detailed","Classic"])
	_toggle(display,"visual_effects","Decorative motion","Show carts, wildlife, seagulls and decorative boats. Roads, buildings, ports, trade connections and military markers remain visible. Weather has its own setting.")
	_toggle(display,"japan_weather","Weather effects (Japan)","Show passing clouds, shadows, rain and snow on the map. This changes only the visuals.")
	controls.japan_closeup.toggled.connect(func(_value: bool): _mark_preset())
	controls.japan_canopy.item_selected.connect(func(_i: int): _mark_preset())
	_mark_preset()
	_pick(display,"dark_theme","Campaign interface",[true,false],["Navy, gold and parchment","Light brown and silver"])
	Ink.label(display,"Fullscreen uses the monitor’s native resolution. Display changes require confirmation.",16,Ink.MUTED).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var audio := _page()
	_slider(audio,"master","Master volume",1)
	_slider(audio,"music","Menu music",1)
	_slider(audio,"effects","Interface sounds",1)
	_toggle(audio,"muted","Mute all audio")
	_button(audio,"Test sound",host._title_audio.play_confirm).size_flags_horizontal = SIZE_SHRINK_END
	var play := _page()
	_pick(play,"difficulty","New campaign difficulty",Prefs.CHOICES.difficulty,Prefs.CHOICES.difficulty)
	_pick(play,"autosave","Autosave interval",Prefs.CHOICES.autosave,["Off","Every month","Every 3 months","Every 6 months","Every year"])
	Ink.label(play,"Autosave rotates three files in your campaigns folder.",16,Ink.MUTED)
	var timeline := _button(play,"Timeline",host._open_historical_timeline)
	timeline.name="HistoricalTimelineButton"
	timeline.tooltip_text="Open the Japan event chronicle and current-date marker. Historical dates, conditions and occurrence status."
	var choices := GridContainer.new()
	choices.columns=2
	choices.add_theme_constant_override("h_separation",40)
	play.add_child(choices)
	for key: String in ["country_names","locations","capitals","armies","borders","preview"]:
		_toggle(choices,"show_"+key,"Province preview (Japan)" if key=="preview" else key.capitalize())
	_slider(play,"pan","Camera speed",10)
	_slider(play,"zoom","Zoom per wheel step",.01)
	var bindings := _page()
	Ink.label(bindings,"Select a binding and press the new key. Escape cancels the change.",16,Ink.MUTED)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation",40)
	bindings.add_child(grid)
	for action: String in codes:
		var row := _row(grid,Keys.TITLES[action])
		var b := _button(row,_caption(action),_start_capture.bind(action))
		b.name = "Key_" + action
		b.accessibility_name = Keys.TITLES[action]
		b.custom_minimum_size.x = 164
		b.add_theme_font_size_override("font_size",16)
		_key_labels[action] = b
	_select(_selected)

func _caption(action:String) -> String:
	return OS.get_keycode_string(codes[action]) if codes[action] != 0 else "Unbound"

func _start_capture(action: String) -> void:
	_capture = action
	_key_labels[action].text = "Press a key…"
	_notice.text = "Escape cancels"

func _stop_capture() -> void:
	if not _capture.is_empty():
		_key_labels[_capture].text = _caption(_capture)
		_capture = ""
		_notice.text = ""

func _input(event: InputEvent) -> void:
	if not visible or not event is InputEventKey or not event.pressed or event.echo: return
	if not _capture.is_empty():
		get_viewport().set_input_as_handled()
		var value := Keys.code_for(event)
		if event.keycode == KEY_ESCAPE or event.physical_keycode == KEY_ESCAPE:
			_stop_capture()
			return
		if (value & KEY_CODE_MASK) in [0,KEY_ALT,KEY_CTRL,KEY_SHIFT,KEY_META]: return
		if _capture.begins_with("pan_") and value & KEY_MODIFIER_MASK:
			_notice.text = "Use an unmodified key for camera movement."
			return
		for other: String in codes:
			if other != _capture and codes[other]==value:
				_notice.text = "Already assigned to " + Keys.TITLES[other]
				return
		codes[_capture] = value
		_stop_capture()
	elif event.keycode == KEY_ESCAPE:
		get_viewport().set_input_as_handled()
		_back()

func _reset() -> void:
	draft = host._preferences.normalize(Prefs.DEFAULTS)
	codes = Keys.DEFAULTS.merged(Keys.JAPAN_DEFAULTS)
	_levels()
	_build()
	_notice.text = "Default values restored. Apply to save."

func _tick() -> void:
	_remaining -= 1
	_notice.text = "Keep these display settings? Reverting in %d s." % _remaining
	if _remaining<=0: _back()

func _back() -> void:
	_stop_capture()
	if _confirming:
		_countdown.stop()
		host._preferences.apply(host,_old)
	else:
		host._title_audio.set_levels(_old.master,_old.music,_old.effects,_old.muted)
	_close()

func _commit() -> void:
	if not _confirming and (_old.window_mode != draft.window_mode or (draft.window_mode==0 and _old.resolution!=draft.resolution)):
		_confirming = true
		host._preferences.apply(host,draft)
		_remaining = 16
		_tick()
		_countdown.start(1)
		_defaults.hide()
		_apply.text = "Keep"
		_cancel.text = "Revert"
		_rows.mouse_behavior_recursive = Control.MOUSE_BEHAVIOR_DISABLED
		_rows.focus_behavior_recursive = Control.FOCUS_BEHAVIOR_DISABLED
		_apply.grab_focus()
		return
	_countdown.stop()
	var bindings := ConfigFile.new()
	for action: String in codes: bindings.set_value("keys",action,codes[action])
	if bindings.save(Keys.FILE) != OK:
		_notice.text = "Could not save your controls."
		if _confirming: _countdown.start(1)
		return
	Keys.install()
	host._refresh_binding_hints()
	host._preferences.apply(host,draft)
	if host._preferences.save() != OK:
		_notice.text = "Could not save preferences."
		if _confirming: _countdown.start(1)
		return
	_close()

func _close() -> void:
	hide()
	host._options = null
	if is_instance_valid(_restore_focus) and _restore_focus.is_visible_in_tree(): _restore_focus.grab_focus()
	host._options_closed()
	queue_free()
