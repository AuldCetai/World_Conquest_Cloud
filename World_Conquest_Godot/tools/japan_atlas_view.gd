extends SceneTree
## Standalone terrain inspection. Native campaign exists only in this process.
## No saves, options or live sessions are opened or updated by the viewer.
const Native = preload("res://ui/native_campaign.gd")
const Detail = preload("res://map/japan_closeup.gd")
const Ink = preload("res://ui/title_style.gd")
var places := [
	["Honshu",Vector2(1510,1510),1.8375], ["Biwa",Vector2(1215,1598),3.2],
	["Kyoto",Vector2(1215,1598),6.4], ["Fuji",Vector2(1724,1556),3.0],
	["Kobe",Vector2(1125.5,1665),18.0], ["Japan",Vector2(1500,1200),0.]
]
var map
var bar: PanelContainer
var btn_style: Button
var btn_politics: Button
var politics := false
var island_stops: Array = []
var stop_index := 0
var passage_index := 0
const PASSAGES := [
	["Korea Strait",Vector2(161,1666),3.7],
	["Tsushima",Vector2(141,1636),12.4],
	["Hwasun caravans",Vector2(-258,1599),24.],
	["Road to Kaesong",Vector2(-328,1165),22.],
	["Okinawa",Vector2(-64,2757),6.5],
	["Yellow Sea",Vector2(-706,1320),1.85],
	["Western passage",Vector2(-1180,3090),1.25],
	["Northern voyage",Vector2(1910,540),.87]]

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
	var chart: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id=="japan_1400")[0]
	if not map.load_scenario(chart.map,chart.polygons):
		push_error("Could not load the Japan map.")
		quit(2)
		return
	var rules := Native.rules()
	rules.map_json = FileAccess.get_file_as_string(chart.map)
	if map.data.centers.has("JPN-000665"):
		places.append(["Ryukyu",map.data.centers["JPN-000665"] + Vector2(17,-22),9.2])
		var sites := Native.read_json("res://data/regions/ryukyu/scenery.json")
		for site: Dictionary in sites.get("sites",[]):
			var fort := Vector2(site.point[0],site.point[1])
			island_stops.append([site.name,fort.lerp(map.data.centers[site.province],.32),24.])
		for id in ["JPN-000680","JPN-000684","JPN-000668"]:
			island_stops.append([map.data.provinces[id].name,map.data.centers[id],24. if id=="JPN-000680" else 16.])
	rules.country = "JASH"
	if map.data.centers.has("JPN-000697"):
		places.append(["Korea",map.data.centers["JPN-000698"],16.])
		if "--korea" in OS.get_cmdline_user_args():
			rules.country = "JJOS"
			rules.default_reveal_map = true
	if "--ryukyu" in OS.get_cmdline_user_args() and places.size() > 6:
		rules.country = "JCHZ"
		rules.default_reveal_map = true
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
	var islands := "--ryukyu" in OS.get_cmdline_user_args()
	var korea := "--korea" in OS.get_cmdline_user_args() and places.size() >= 8
	place(7 if korea else 6 if islands else 0)
	if "--seaways" in OS.get_cmdline_user_args(): shortcut(KEY_9)
	await RenderingServer.frame_post_draw
	if "--check-atlas" in OS.get_cmdline_user_args():
		if korea:
			if not map.visible_map_rect().has_point(map.world_to_screen(map.data.centers["JPN-000698"])):
				quit(6)
				return
			print("Korea atlas ready")
			if map._merchant_seas==null or map._merchant_seas.open_routes==0:
				quit(7)
				return
			for stop: Array in PASSAGES:
				shortcut(KEY_9)
				if not map.visible_map_rect().has_point(map.world_to_screen(stop[1])):
					quit(8)
					return
			print("Seaways ready")
		elif islands:
			if places.size()<7 or map.background_layer._regions == null or not map.visible_map_rect().has_point(map.world_to_screen(map.data.centers["JPN-000665"])):
				quit(5)
				return
			print("Ryukyu atlas ready")
		elif not map.background_layer.atlas_weight > .95 or not map.road_layer._atlas:
			quit(4)
			return
		print("Japan A2 viewer ready")
		quit()

func place(i: int) -> void:
	if i < 0 or i >= places.size(): return
	root.title = "World Conquest     /     Japan     /     "+str(places[i][0])
	if places[i][2] == 0.:
		map.fit_map()
		return
	map._fitted = false
	map.zoom = minf(map.maximum_zoom, float(places[i][2])*map.size.y/900.)
	map.offset = map.size*.5 - places[i][1]*map.zoom
	map._apply_camera()

func show_politics(active: bool) -> void:
	politics = active
	map.political_layer.visible = active
	map.set_display_options({"show_borders":active,"show_country_names":active})
	btn_politics.set_pressed_no_signal(active)

func shortcut(key: int) -> void:
	match key:
		KEY_1,KEY_2,KEY_3,KEY_4,KEY_5,KEY_6,KEY_7,KEY_8: place(key-KEY_1)
		KEY_9:
			if map._merchant_seas==null: return
			var visit: Array = PASSAGES[passage_index]
			map._fitted = false
			map.zoom = minf(map.maximum_zoom, float(visit[2])*map.size.y/900.)
			map.offset = map.size*.5 - visit[1]*map.zoom
			map._apply_camera()
			root.title = "World Conquest     /     Trade     /     "+str(visit[0])
			passage_index = (passage_index+1) % PASSAGES.size()
		KEY_ESCAPE: quit()
		KEY_H: bar.visible = not bar.visible
		KEY_P: show_politics(not politics)
		KEY_R:
			if island_stops.is_empty(): return
			var stop: Array = island_stops[stop_index]
			map._fitted = false
			map.zoom = minf(map.maximum_zoom,stop[2])
			map.offset = map.size*.5 - stop[1]*map.zoom
			map._apply_camera()
			root.title = "World Conquest     /     Ryukyu     /     "+str(stop[0])
			stop_index = (stop_index+1) % island_stops.size()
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
	for i in places.size():
		var hint: String = "Visit "+places[i][0]
		if i == 6: hint += ". Press R to cycle through castles, reefs and forests."
		if i == 7: hint += ". Press 9 to cycle through shipping lanes, caravans and groves."
		button(row,"%d  %s"%[i+1,places[i][0]],KEY_1+i,hint)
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
