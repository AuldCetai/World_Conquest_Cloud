extends PanelContainer
## Both bars follow the same player, including after a day or menu change.
const Ink = preload("res://ui/title_style.gd")
const Soundtrack = preload("res://ui/title_audio.gd")

class TransportButton extends Button:
	var icon_kind := ""

	func _draw() -> void:
		var ink := Color("#fff4d1") if is_hovered() else Color("#f0c675")
		var c := (size * .5).round()
		if icon_kind == "Pause":
			for x in [-5, 1]:
				draw_rect(Rect2(c + Vector2(x, -6), Vector2(4, 12)), ink)
			return
		var sign_x := -1. if icon_kind == "Previous" else 1.
		var skip := icon_kind != "Play"
		var edge := 4. if skip else 6.
		draw_colored_polygon(PackedVector2Array([
			c + Vector2(-5. * sign_x, -6.), c + Vector2(edge * sign_x, 0.), c + Vector2(-5. * sign_x, 6.)
		]), ink)
		if skip: draw_rect(Rect2(c + Vector2(4 if sign_x > 0 else -6, -6), Vector2(2, 12)), ink)

var audio: Soundtrack
var track := Label.new()
var play: TransportButton
var seek_bar := HSlider.new()
var _elapsed := Label.new()
var _duration := Label.new()
var _clock := Timer.new()
var _drag_track := -1

func setup(player: Soundtrack, title: bool) -> void:
	name = "MusicBar"
	audio = player
	theme = Ink.make()
	add_theme_stylebox_override("panel", Ink.plate("#0d201bdc" if title else "#0a1922dc", "#9d8452", 1, 2))
	custom_minimum_size = Vector2(232 if title else 484, 54 if title else 32)
	var layout: BoxContainer = VBoxContainer.new() if title else HBoxContainer.new()
	layout.add_theme_constant_override("separation", 0 if title else 6)
	add_child(layout)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 1)
	row.size_flags_vertical = SIZE_EXPAND_FILL
	if not title: row.custom_minimum_size.x = 262
	layout.add_child(row)
	_button(row, "Previous", audio.skip.bind(-1))
	track.name = "Track"
	track.add_theme_font_size_override("font_size", 14)
	track.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	track.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	track.size_flags_horizontal = SIZE_EXPAND_FILL
	track.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	track.mouse_filter = MOUSE_FILTER_STOP
	row.add_child(track)
	play = _button(row, "PlayPause", audio.toggle_pause)
	_button(row, "Next", audio.skip.bind(1))
	if title:
		for control in row.get_children():
			if control is Button: control.custom_minimum_size.x = 26
		track.add_theme_font_size_override("font_size", 13)
	_build_timeline(layout)
	add_child(_clock)
	_clock.wait_time = .1
	_clock.timeout.connect(_update_position)
	visibility_changed.connect(_refresh)
	audio.playback_changed.connect(_refresh)
	_refresh()

func _build_timeline(layout: BoxContainer) -> void:
	var line := HBoxContainer.new()
	line.size_flags_horizontal = SIZE_EXPAND_FILL
	line.add_theme_constant_override("separation", 2)
	layout.add_child(line)
	for label: Label in [_elapsed, _duration]:
		label.name = "Elapsed" if label == _elapsed else "Duration"
		label.add_theme_font_size_override("font_size", 12)
		label.add_theme_color_override("font_color", Ink.GOLD if label == _elapsed else Ink.IVORY)
		label.custom_minimum_size.x = 37
		label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
		label.mouse_filter = MOUSE_FILTER_IGNORE
	seek_bar.name = "Seek"
	seek_bar.accessibility_name = "Track position in seconds"
	seek_bar.tooltip_text = "Click or drag to seek"
	seek_bar.step = .01
	seek_bar.scrollable = false
	seek_bar.focus_mode = FOCUS_NONE
	seek_bar.custom_minimum_size = Vector2(100, 21)
	seek_bar.size_flags_horizontal = SIZE_EXPAND_FILL
	seek_bar.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	seek_bar.add_theme_stylebox_override("slider", Ink.plate("#263832", "#827449", 1, 2))
	for key in ["grabber_area", "grabber_area_highlight"]:
		seek_bar.add_theme_stylebox_override(key, Ink.plate("#d1a353", "#f0ca7c", 1, 2))
	for key in ["grabber", "grabber_highlight", "grabber_disabled"]:
		var knob := GradientTexture2D.new()
		knob.width = 14
		knob.height = 14
		knob.fill = GradientTexture2D.FILL_RADIAL
		knob.fill_from = Vector2(.5,.5)
		knob.fill_to = Vector2(1.,.5)
		knob.gradient = Gradient.new()
		knob.gradient.offsets = PackedFloat32Array([0., .62, .72, .83, 1.])
		var center := Color("#fff9d8") if key == "grabber_highlight" else Ink.GOLD
		knob.gradient.colors = PackedColorArray([center, Ink.GOLD, Ink.IVORY, Color("#6a4e21"), Color.TRANSPARENT])
		seek_bar.add_theme_icon_override(key, knob)
	line.add_child(_elapsed)
	line.add_child(seek_bar)
	line.add_child(_duration)
	seek_bar.drag_started.connect(func(): _drag_track = audio.selected)
	seek_bar.value_changed.connect(_preview_position)
	seek_bar.drag_ended.connect(_finish_seek)

func _timecode(seconds: float) -> String:
	var whole := floori(maxf(0., seconds))
	return "%d:%02d" % [floori(whole / 60.), whole % 60]

func _preview_position(seconds: float) -> void:
	_elapsed.text = _timecode(seconds)

func _finish_seek(_changed: bool) -> void:
	# Never apply a drag to the following song if a track ended mid-drag.
	if _drag_track == audio.selected: audio.seek_to(seek_bar.value)
	_drag_track = -1
	_update_position()

func _update_position() -> void:
	if _drag_track >= 0: return
	seek_bar.set_value_no_signal(audio.playhead())
	_preview_position(seek_bar.value)

func _button(row: HBoxContainer, key: String, action: Callable) -> TransportButton:
	var b := TransportButton.new()
	b.name = key
	b.icon_kind = key
	b.focus_mode = FOCUS_NONE
	b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	b.tooltip_text = key + " track"
	b.accessibility_name = b.tooltip_text
	b.custom_minimum_size = Vector2(32, 28)
	b.add_theme_stylebox_override("normal", StyleBoxEmpty.new())
	b.add_theme_stylebox_override("hover", Ink.plate("#5e513680","#c19f57"))
	b.add_theme_stylebox_override("pressed", Ink.plate("#826234","#f6d487"))
	b.pressed.connect(action)
	row.add_child(b)
	return b

func _refresh() -> void:
	if not is_visible_in_tree():
		_clock.stop()
		_drag_track = -1
		return
	track.text = Soundtrack.TRACKS[audio.selected][0]
	track.tooltip_text = "%d / %d   %s" % [audio.selected + 1, Soundtrack.TRACKS.size(), track.text]
	play.icon_kind = "Play" if audio.paused else "Pause"
	play.tooltip_text = play.icon_kind + " music"
	play.accessibility_name = play.tooltip_text
	play.queue_redraw()
	var length := audio.duration()
	seek_bar.editable = length > 0.
	seek_bar.max_value = maxf(.01, length)
	_duration.text = _timecode(length)
	_update_position()
	if audio.paused or length <= 0.: _clock.stop()
	elif _clock.is_stopped(): _clock.start()
