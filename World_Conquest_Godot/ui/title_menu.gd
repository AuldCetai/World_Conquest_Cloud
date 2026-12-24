extends Control
## Painted title and the five native controls are separate so focus, text
## scale and accessibility remain usable on every aspect ratio.
const Ink = preload("res://ui/title_style.gd")
const WALL := "res://Assets/backgrounds/japan_menu_dawn.png"
const CAPTIONS := {"Continue":"Continue", "NewCampaign":"Begin Chronicle", "LoadCampaign":"Open Chronicle", "Options":"Options", "ExitGame":"Leave"}
var host: Control
var buttons := {}
var art := TextureRect.new()
var dawn := preload("res://ui/dawn_scene.gd").new()
var _shade := TextureRect.new()
var _title := Label.new()
var _line := ColorRect.new()
var _status := Label.new()
var _version := Label.new()
var music_bar := preload("res://ui/music_bar.gd").new()
var _waiting := false

func setup(parent: Control) -> void:
	host = parent
	name = "TitleMenu"
	set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	theme = Ink.make()
	clip_contents = true
	art.name = "Dawn"
	art.texture = host._texture(WALL)
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(art)
	if art.texture != null:
		art.add_child(dawn)
		dawn.setup(art)
	else:
		dawn.free()
	var paint := Gradient.new()
	paint.offsets = PackedFloat32Array([0.0, .185, .285, .42, .58, 1.0])
	paint.colors = PackedColorArray([Color("#02110ed2"),Color("#051510a8"),Color("#03150ea0"),Color("#0c190f22"),Color.TRANSPARENT,Color.TRANSPARENT])
	var tex := GradientTexture1D.new()
	tex.gradient = paint
	_shade.texture = tex
	_shade.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_shade.mouse_filter = MOUSE_FILTER_IGNORE
	add_child(_shade)
	_shade.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_title.name = "Title"
	_title.text = "World Conquest"
	_title.add_theme_font_override("font",Ink.serif())
	_title.add_theme_color_override("font_color",Color("#fff6d8"))
	_title.add_theme_color_override("font_shadow_color",Color("#070905c8"))
	_title.add_theme_constant_override("shadow_offset_x",2)
	_title.add_theme_constant_override("shadow_offset_y",4)
	add_child(_title)
	_line.color = Ink.GOLD
	add_child(_line)
	for key: String in CAPTIONS:
		var b := Button.new()
		b.name = key
		b.text = CAPTIONS[key]
		b.accessibility_name = b.text
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.focus_mode = Control.FOCUS_ALL
		b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
		b.add_theme_stylebox_override("normal",Ink.plate("#0f211bd9","#7b7954",1))
		b.add_theme_stylebox_override("hover",Ink.plate("#142820ef","#f6d487",2))
		b.add_theme_stylebox_override("focus",Ink.plate("#00000000","#ffd580",2))
		b.add_theme_stylebox_override("pressed",Ink.plate("#3f3722ef","#ffda80",2))
		b.add_theme_stylebox_override("disabled",Ink.plate("#101e17b5","#656344",1))
		b.add_theme_color_override("font_disabled_color",Color("#a3a998"))
		add_child(b)
		var arrow := Label.new()
		arrow.name = "Chevron"
		arrow.text = "›"
		arrow.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		arrow.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
		arrow.add_theme_color_override("font_color",Ink.GOLD)
		arrow.mouse_filter = MOUSE_FILTER_IGNORE
		b.add_child(arrow)
		arrow.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		arrow.hide()
		b.mouse_entered.connect(func():
			if visible and not b.disabled and not _waiting and host._title_available(): b.grab_focus())
		b.focus_entered.connect(func():
			arrow.show()
			if visible and not _waiting: host._title_audio.play_hover())
		b.focus_exited.connect(arrow.hide)
		b.pressed.connect(_press.bind(key))
		buttons[key] = b
	add_child(music_bar)
	music_bar.setup(host._title_audio, true)
	add_child(_status)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status.add_theme_font_size_override("font_size",18)
	_status.add_theme_color_override("font_color",Ink.GOLD)
	_status.add_theme_color_override("font_shadow_color",Color.BLACK)
	_status.add_theme_constant_override("shadow_offset_x",1)
	_status.add_theme_constant_override("shadow_offset_y",1)
	_version.name = "VersionCounter"
	_version.text = "v%s" % str(ProjectSettings.get_setting("application/config/version", ""))
	_version.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_version.set_anchors_preset(Control.PRESET_BOTTOM_RIGHT)
	_version.grow_horizontal = Control.GROW_DIRECTION_BEGIN
	_version.grow_vertical = Control.GROW_DIRECTION_BEGIN
	_version.add_theme_color_override("font_color", Color.WHITE)
	_version.add_theme_color_override("font_shadow_color", Color.BLACK)
	_version.add_theme_constant_override("shadow_offset_x", 1)
	_version.add_theme_constant_override("shadow_offset_y", 1)
	add_child(_version)
	resized.connect(_layout)
	_layout()

func _layout() -> void:
	if size.x < 1 or size.y < 1 or buttons.is_empty(): return
	if art.texture != null:
		var original := art.texture.get_size()
		art.size = original * maxf(size.x / original.x,size.y / original.y)
		var crop := (size - art.size) * Vector2(.66,.235)
		# Keep the entire sailing line in frame on ultrawide displays.
		crop.y = minf(crop.y,size.y-art.size.y*.865)
		art.position = crop.round()
	var u := minf(size.x/1152.0,size.y/648.0)
	var left := roundf(size.x*.078)
	var middle := roundf(size.y*.534)
	var title_px := maxi(38,roundi(minf(size.x*.049,size.y*.094)))
	_title.add_theme_font_size_override("font_size",title_px)
	_title.reset_size()
	_title.position = Vector2(left-2,middle-134*u-_title.size.y*.5).round()
	_line.position = Vector2(left+1,middle-67*u).round()
	_line.size = Vector2(roundf(57*u),maxf(2,roundf(1.7*u)))
	var y := middle-39*u
	for b: Button in buttons.values():
		var fs := maxi(16,roundi(17*u))
		b.add_theme_font_size_override("font_size",fs)
		for state in ["normal","disabled","focus","pressed","hover"]:
			b.get_theme_stylebox(state).content_margin_left = roundf(19*u)
		b.position = Vector2(left,y).round()
		b.size = Vector2(maxf(214*u,198),maxf(44*u,37)).round()
		b.get_node("Chevron").offset_right = -roundf(16*u)
		b.get_node("Chevron").add_theme_font_size_override("font_size",roundi(22*u))
		y += maxf(55*u,44)
	music_bar.size = Vector2(buttons.ExitGame.size.x, clampf(52*u, 54, 72)).round()
	music_bar.position = Vector2(left, minf(y + 7*u, size.y - music_bar.size.y - 6)).round()
	_status.position = music_bar.position + Vector2(music_bar.size.x + 14, 0)
	_status.size = Vector2(maxf(200, size.x - _status.position.x - 20), maxf(42, size.y-y-8))
	_version.add_theme_font_size_override("font_size", clampi(roundi(14*u), 12, 18))
	var version_size := _version.get_combined_minimum_size()
	_version.offset_left = -18 - version_size.x
	_version.offset_top = -12 - version_size.y
	_version.offset_right = -18
	_version.offset_bottom = -12

func set_options_open(active: bool) -> void:
	focus_behavior_recursive = Control.FOCUS_BEHAVIOR_DISABLED if active else Control.FOCUS_BEHAVIOR_INHERITED
	for child in get_children():
		if child is Control and child != art and child != _shade: child.visible = not active

func present() -> void:
	_waiting = false
	show()
	_status.text = ""
	var live: bool = not host.state.is_empty()
	var path: String = "" if live else host._files.recent()
	var resume: Button = buttons.Continue
	resume.disabled = not live and path.is_empty()
	resume.tooltip_text = "Return to the paused campaign" if live else ("Continue " + path.get_file() if not path.is_empty() else "Save or load a campaign to enable Continue.")
	resume.mouse_default_cursor_shape = CURSOR_ARROW if resume.disabled else CURSOR_POINTING_HAND
	var enabled: Array = buttons.values().filter(func(b: Button):return not b.disabled)
	for i in enabled.size():
		var b: Button = enabled[i]
		b.focus_neighbor_top = b.get_path_to(enabled[i-1])
		b.focus_neighbor_bottom = b.get_path_to(enabled[(i+1)%enabled.size()])
		b.focus_next = b.focus_neighbor_bottom
		b.focus_previous = b.focus_neighbor_top
	enabled[0].grab_focus()
	host._title_audio.set_music_active(true)

func status(message: String) -> void:
	_status.text = message

func _press(key: String) -> void:
	if _waiting or not host._title_available(): return
	_status.text = ""
	host._title_audio.play_confirm()
	match key:
		"Continue":
			if not host.state.is_empty():
				host._resume_from_title()
			else:
				var path: String = host._files.recent()
				if path.is_empty():
					present()
					status("The last save is missing. Choose Load Campaign.")
					return
				_waiting = true
				status("Loading campaign…")
				await get_tree().process_frame
				await get_tree().process_frame
				if not host._quitting: host._load_saved(path)
				_waiting = false
		"NewCampaign","LoadCampaign":
			if host.state.is_empty():
				_open_campaign(key)
				return
			var confirm := ConfirmationDialog.new()
			confirm.title = CAPTIONS[key]
			confirm.dialog_text = "Replacing the open campaign will discard unsaved progress. Continue?"
			confirm.ok_button_text = CAPTIONS[key]
			host._theme_dialog(confirm)
			host.add_child(confirm)
			confirm.confirmed.connect(func():
				confirm.hide()
				confirm.queue_free()
				_open_campaign.call_deferred(key))
			confirm.canceled.connect(confirm.queue_free)
			confirm.popup_centered()
		"Options": host._open_options()
		"ExitGame": host._exit_from_title()

func _open_campaign(key: String) -> void:
	if key == "NewCampaign": host._show_setup()
	else: host._file_dialog(false)
