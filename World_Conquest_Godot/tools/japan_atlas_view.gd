extends SceneTree
## Standalone terrain inspection. Native campaign exists only in this process.
## No saves, options or live sessions are opened or updated by the viewer.
const Native = preload("res://ui/native_campaign.gd")
const Detail = preload("res://map/japan_closeup.gd")
const Ink = preload("res://ui/title_style.gd")
const REGION := "res://data/scenarios/japan_1400/"
const PLACES := [
	["Honshu",Vector2(1510,1510),1.8375], ["Biwa",Vector2(1215,1598),3.2],
	["Kyoto",Vector2(1215,1598),6.4], ["Fuji",Vector2(1724,1556),3.0],
	["Kobe",Vector2(1125.5,1665),18.0], ["Japan",Vector2(1500,1200),0.]
]
var map
var bar: PanelContainer
var btn_style: Button
var btn_politics: Button
var politics := false

class Keys extends Node:
	var action: Callable
	func _input(event: InputEvent) -> void:
		if event is InputEventKey and event.pressed and not event.echo:
			action.call(event.keycode)

func _initialize() -> void:
	open.call_deferred()

func open() -> void:
	root.content_scale_size = Vector2i(1280,720)
	root.size = root.content_scale_size
	root.min_size = Vector2i(800,450)
	root.title = "World Conquest     /     Japan     /     Landscape"
	map = preload("res://map/WorldMap.tscn").instantiate()
	root.add_child(map)
	await process_frame
	map.show_preview = false
	if not map.load_scenario(REGION+"map.json",REGION+"polygons.json"):
		push_error("Could not load the Japan map.")
		quit(2)
		return
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(REGION+"map.json")
	rules.country = "JASH"
	rules.seed = 235
	var scene := Native.invoke("start",rules)
	if not scene.get("ok",false):
		push_error(scene.get("message","Could not prepare Japan."))
		quit(3)
		return
	for id: String in map.data.province_ids: scene.visibility[id] = 2
	map.apply_state(scene)
	map.set_map_mode("Political")
	map.set_closeup(true)
	map.set_display_options({"show_country_names":false,"show_armies":false,"show_locations":true,"show_capitals":true})
	map.highlight_layer.hide()
	var keys := Keys.new()
	keys.action = shortcut
	root.add_child(keys)
	Engine.max_fps = 60
	make_bar()
	show_politics(false)
	place(0)
	await RenderingServer.frame_post_draw
	if "--check-atlas" in OS.get_cmdline_user_args():
		if not map.background_layer.atlas_weight > .95 or not map.road_layer._atlas:
			quit(4)
			return
		print("Japan A2 viewer ready")
		quit()

func place(i: int) -> void:
	if PLACES[i][2] == 0.:
		map.fit_map()
		return
	map._fitted = false
	map.zoom = minf(map.maximum_zoom, float(PLACES[i][2])*map.size.y/900.)
	map.offset = map.size*.5 - PLACES[i][1]*map.zoom
	map._apply_camera()

func show_politics(active: bool) -> void:
	politics = active
	map.political_layer.visible = active
	map.set_display_options({"show_borders":active,"show_country_names":active})
	btn_politics.set_pressed_no_signal(active)

func shortcut(key: int) -> void:
	match key:
		KEY_1,KEY_2,KEY_3,KEY_4,KEY_5,KEY_6: place(key-KEY_1)
		KEY_ESCAPE: quit()
		KEY_H: bar.visible = not bar.visible
		KEY_P: show_politics(not politics)
		KEY_TAB,KEY_F10:
			var enabled: bool = map.toggle_closeup()
			btn_style.text = "Tab    A2" if enabled else "Tab    Classic"
			btn_style.set_pressed_no_signal(enabled)
		KEY_F11:
			root.mode = Window.MODE_WINDOWED if root.mode==Window.MODE_FULLSCREEN else Window.MODE_FULLSCREEN

func button(row: HBoxContainer, title: String, key: int, tip: String) -> Button:
	var item := Button.new()
	item.text = title
	item.focus_mode = Control.FOCUS_NONE
	item.custom_minimum_size.x = 94
	item.tooltip_text = tip
	item.pressed.connect(shortcut.bind(key))
	row.add_child(item)
	return item

func make_bar() -> void:
	bar = PanelContainer.new()
	bar.theme = Ink.make()
	bar.theme.default_font_size = 16
	bar.add_theme_stylebox_override("panel",Ink.plate("#0c1a17f5","#89794e",1,7))
	var row := HBoxContainer.new()
	bar.add_child(row)
	root.add_child(bar)
	var title := Ink.label(row,"   Japan   /   1400    ",18,Ink.GOLD,true)
	title.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	for i in PLACES.size():
		button(row,"%d   %s"%[i+1,PLACES[i][0]],KEY_1+i,"Visit "+PLACES[i][0])
	btn_style = button(row,"Tab    A2",KEY_TAB,"Compare with the classic map at this position.")
	btn_style.toggle_mode = true
	btn_style.button_pressed = true
	btn_style.custom_minimum_size.x = 128
	btn_politics = button(row,"P    Borders",KEY_P,"Toggle political colours, borders and names.")
	btn_politics.toggle_mode = true
	button(row,"H    Hide",KEY_H,"Press H again to restore controls. F11 toggles full screen. Esc exits.")
	bar.resized.connect(align_bar)
	root.size_changed.connect(align_bar)
	align_bar()

func align_bar() -> void:
	bar.position = Vector2(roundf((root.get_visible_rect().size.x-bar.size.x)*.5),root.get_visible_rect().size.y-bar.size.y-16.)
