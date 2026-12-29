extends Button
## Geographic landmarks are camera bookmarks. They never pick a province,
## open the inspector, add a sighting or change a campaign's fog settings.
const Art = preload("res://ui/campaign_style.gd")
const Keys = preload("res://ui/keybindings.gd")
const ORIGIN := Vector2(128.5, 45.8)
const DEGREES := Vector2(17.8 / 3000.0, -16.1 / 2400.0)
# Chart longitude continues east across the date line. Display wraps at 180°.
# Last number is the intended north-south span, in map units.
const COURSES := [
	["East Asia", 124.5, 34.0, 5750.0],
	["Burma · Andaman Sea", 95.1, 12.7, 1880.0],
	["Hawaiian Islands", 202.55, 20.75, 920.0],
	["Coral Sea", 155.0, -17.5, 2560.0],
	["South Pacific", 183.0, -35.0, 3200.0],
	["Antarctic coast", 168.3, -70.3, 1810.0],
]
var chart: Control
var panel := Art.frame("strip")
var _targets: Array[Vector2] = []
var _rows: Array[Button] = []
var _highlight := -1
var _position_label := Label.new()

static func projected(row: Array) -> Vector2:
	return (Vector2(row[1],row[2])-ORIGIN)/DEGREES

static func coordinates(target: Vector2) -> String:
	var ll := target*DEGREES + ORIGIN
	var lon := wrapf(ll.x,-180.0,180.0)
	return "%.1f°%s  %.1f°%s" % [absf(ll.y),"N" if ll.y>=0 else "S",absf(lon),"E" if lon>=0 else "W"]

func setup(overview: Control) -> void:
	chart = overview
	name = "SeaCompass"
	focus_mode = Control.FOCUS_NONE
	mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	accessibility_name = "Sea chart"
	size = Vector2(44,44)
	position = Vector2(-size.x-5,0)
	for state in ["normal","hover","pressed","disabled","focus"]:
		add_theme_stylebox_override(state,StyleBoxEmpty.new())
	pressed.connect(toggle)
	mouse_entered.connect(queue_redraw)
	mouse_exited.connect(queue_redraw)
	panel.name = "SeaChart"
	panel.hide()
	add_child(panel)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation",4)
	panel.add_child(column)
	var heading := HBoxContainer.new()
	column.add_child(heading)
	var title := Label.new()
	title.text = "Sea chart"
	title.add_theme_color_override("font_color",Art.GOLD)
	title.add_theme_font_size_override("font_size",19)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.add_child(title)
	_position_label.add_theme_color_override("font_color",Art.GOLD)
	_position_label.add_theme_font_size_override("font_size",14)
	heading.add_child(_position_label)
	var close := Button.new()
	close.text = "×"
	close.add_theme_font_size_override("font_size",13)
	close.focus_mode = Control.FOCUS_NONE
	close.tooltip_text = "Close sea chart"
	close.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	close.pressed.connect(dismiss)
	heading.add_child(close)
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation",4)
	grid.add_theme_constant_override("v_separation",3)
	column.add_child(grid)
	for i in COURSES.size():
		var entry: Array = COURSES[i]
		var point := projected(entry)
		_targets.append(point)
		var row := Button.new()
		row.focus_mode = Control.FOCUS_NONE
		row.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
		row.alignment = HORIZONTAL_ALIGNMENT_LEFT
		row.custom_minimum_size = Vector2(190,28)
		row.text = entry[0]
		row.tooltip_text = "%s\nMove the camera. Unexplored territory stays hidden." % coordinates(point)
		row.accessibility_name = row.text + " · " + coordinates(point)
		row.add_theme_font_size_override("font_size",15)
		row.mouse_entered.connect(_mark.bind(i))
		row.pressed.connect(_go.bind(i))
		grid.add_child(row)
		_rows.append(row)
	chart.resized.connect(_align)
	panel.resized.connect(_align)
	visibility_changed.connect(_close_hidden)
	refresh_hint()
	set_process_input(false)
	hide()

func refresh_hint() -> void:
	tooltip_text = "Sea chart  ·  %s\nChoose a destination with the mouse or arrow keys and Enter.\n%s  ·  Fit map     %s  ·  Capital" % [Keys.caption("sea_chart"),Keys.caption("fit"),Keys.caption("capital")]

func configure(bounds: Rect2, regional: bool) -> void:
	dismiss()
	visible = regional and bounds.has_point(_targets.back()) and bounds.has_point(_targets[2])
	if visible: _align()

func _align() -> void:
	panel.position = Vector2(-panel.size.x-5,chart.size.y-panel.size.y)

func _close_hidden() -> void:
	if not is_visible_in_tree(): dismiss()

func toggle() -> void:
	if not is_visible_in_tree(): return
	if panel.visible:
		dismiss()
		return
	refresh_hint()
	panel.show()
	panel.reset_size()
	_align()
	set_process_input(true)
	_mark(0)
	queue_redraw()

func dismiss() -> void:
	if not panel.visible: return
	panel.hide()
	set_process_input(false)
	_mark(-1)
	queue_redraw()

func _mark(index: int) -> void:
	if _highlight == index: return
	if _highlight >= 0:
		_rows[_highlight].remove_theme_color_override("font_color")
		_rows[_highlight].remove_theme_stylebox_override("normal")
	_highlight = index
	if index >= 0:
		_rows[index].add_theme_color_override("font_color",Art.GOLD)
		_rows[index].add_theme_stylebox_override("normal",_rows[index].get_theme_stylebox("hover"))
		_position_label.text = coordinates(_targets[index])
	chart.queue_redraw()

func _go(index: int) -> void:
	if not panel.visible or index < 0: return
	var view := chart.map_view as Control
	var extent := float(COURSES[index][3])
	dismiss()
	view.focus_position(_targets[index],view.visible_map_rect().size.y / extent)
	view.grab_focus()

func _input(event: InputEvent) -> void:
	if event is InputEventMouseButton and event.pressed:
		if not panel.get_global_rect().has_point(event.position) and not get_global_rect().has_point(event.position):
			dismiss()
		return
	if event is not InputEventKey or not event.pressed: return
	var key := Keys.code_for(event)
	var focused := get_viewport().gui_get_focus_owner()
	if focused is LineEdit or focused is TextEdit:
		dismiss()
		return
	if key != 0 and (key == KEY_ESCAPE or Keys.matches(event,"deselect")):
		dismiss()
	elif key in [KEY_LEFT,KEY_RIGHT,KEY_UP,KEY_DOWN]:
		if Keys.is_bound(key): return
		var step := 2 if key in [KEY_UP,KEY_DOWN] else 1
		_mark(posmod(_highlight + step*(1 if key in [KEY_RIGHT,KEY_DOWN] else -1),_rows.size()))
	elif key in [KEY_ENTER,KEY_KP_ENTER]:
		if Keys.is_bound(key): return
		if not event.echo: _go(_highlight)
	else: return
	get_viewport().set_input_as_handled()

func point_on_chart() -> Vector2:
	return _targets[_highlight] if _highlight>=0 else Vector2.INF

func _draw() -> void:
	var p := size * .5
	var ink := Color("#ffe4a0") if is_hovered() or panel.visible else Art.GOLD
	draw_circle(p,21,Color("#08131a"),true,-1,true)
	draw_circle(p,20,ink,false,1.3,true)
	draw_circle(p,16,Color("#806d49"),false,1,true)
	for i in 16:
		var ray := Vector2.UP.rotated(i*TAU/16.0)
		draw_line(p+ray*16,p+ray*18,ink,1,true)
	for i in 8:
		var ray := Vector2.UP.rotated(i*TAU/8.0)
		var wing := ray.orthogonal()*(3.25 if i%2==0 else 1.8)
		var tip := p+ray*(15 if i%2==0 else 10)
		var hue := Color("#ef7556") if i==0 else ink
		draw_colored_polygon(PackedVector2Array([p,p-wing,tip]),hue)
		draw_colored_polygon(PackedVector2Array([p,tip,p+wing]),hue.darkened(.45))
	draw_circle(p,3.8,Art.NAVY,true,-1,true)
	draw_circle(p,2,ink,true,-1,true)

