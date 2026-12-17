extends "res://tools/regression_ryukyu_scenery.gd"
## Render the Japanese mainland in the same state and light across revisions.
const PLACES := [
	["Kyoto",1225.,1606.,22.],["Biwa",1215.,1598.,10.],
	["Kobe",1126.,1664.,18.],["Sakai",1187.,1691.,11.],["Nagasaki",240.,1943.,16.],
	["Himeji",1043.,1635.,23.],["Grove",1215.,1598.,24.],["Shikoku",918.,1776.,18.],
	["Kagoshima",350.,2116.,14.],["Kofu",1697.,1512.,18.],["Fuji",1724.,1556.,8.],
	["Osaka",1176.,1659.,6.6],["Izumo",699.,1576.,20.],["Mutsu",2130.,679.,12.],
	["Hokkaido",2451.,394.,14.],["Tsushima",133.,1729.,10.],
	["Kansai",1214.,1605.,2.8],["Japan",1480.,1400.,.53],
	["Nago",-82.,2864.,24.],["Cranes",1236.,1589.,24.],
	["KobeWide",1126.,1664.,5.],["KobeQuay",1147.,1654.,24.],
	["BayWide",350.,2116.,5.],["BaySpit",369.4,2115.3,24.],
	["Outlet",1248.,1614.,24.]
]

# Exercise every shipped quarter plan so clearing the courts can never
# silently reduce the number of streetside addresses in a campaign.
func check_towns() -> void:
	const Halls = preload("res://map/japan_landmarks.gd")
	var layer = map.building_layer
	var layouts: Array = layer._layouts
	check(layouts.size()>=12 and Halls.SITES.size()==20,"District layouts loaded")
	var minimum: int = layer._kinds.size()*layer.THRESHOLDS.size()
	for id: String in Halls.SITES:
		check(Halls.WIDTH.has(id),id+" width")
		for layout: Dictionary in layouts:
			layer._layouts = [layout]
			layer._plans.erase(id)
			var plan: Dictionary = layer._plan(id)
			check(plan.get("points",[]).size()==minimum,id+" full street capacity")
			check(plan.get("sites",{}).size()==layer.QuarterAtlas.TYPES.size()+1,id+" all special lots")
		layer._plans.erase(id)
	layer._layouts = layouts

func run() -> void:
	await open()
	if not is_instance_valid(bar): return
	bar.hide()
	map.set_weather_enabled(false)
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	map.atmosphere_layer.set_wave_preview(true,17.)
	for surface in [map.background_layer._regions._ocean,map.background_layer._regions._terrain]:
		surface.set_shader_parameter("preview_clock",17.)
	for place in PLACES:
		var at := Vector2(place[1],place[2])
		await aim(at,place[3])
		await process_frame
		if place[0]=="Cranes":
			map._passage.set_process(false)
			map._passage.show_time(13.,0.)
			check(map._passage._used>=3,"Cranes in flight")
		await RenderingServer.frame_post_draw
		var frame := root.get_texture().get_image()
		check(frame != null and not frame.is_empty(),place[0]+" rendered")
		if not output.is_empty(): check(frame.save_jpg(output.path_join(place[0]+".jpg"),.99)==OK,place[0]+" written")
		check(map.world_to_screen(at).distance_to(map.size*.5)<.2,place[0]+" camera")
	check_towns()
	print("Homeland ",checks," checks, ",faults," failures")
	quit(1 if faults else 0)
