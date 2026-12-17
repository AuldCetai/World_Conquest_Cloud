extends "res://tools/regression_ryukyu_scenery.gd"
## Run with -- --smoke --ryukyu --qa-output=ABSOLUTE_DIRECTORY
## Tests use the actual monthly snapshot and advance an isolated world.
const COAST := Vector2(-89.,2867.)

func compare_codes(snapshot: Dictionary, label: String) -> void:
	var world: Dictionary = Native.invoke("save").state
	var ids: Array = world.provinces.keys()
	ids.sort()
	var codes: String = snapshot.get("weather_codes","")
	if not check(codes.length()==ids.size(),label+" weather count"): return
	for i in ids.size():
		var id: String = ids[i]
		var expected := str(int(world.provinces[id].weather_index)) if snapshot.visibility[id]==2 else "-"
		if not check(expected==codes[i],label+" "+id): return

func picture(seconds: float) -> Image:
	await process_frame
	map._weather.set_time(seconds)
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()

func difference(frame: Image, source: Image) -> float:
	var error := 0.
	var count := 0
	for x in range(10,frame.get_width(),18):
		for y in range(10,frame.get_height(),18):
			var diff := frame.get_pixel(x,y)-source.get_pixel(x,y)
			error += absf(diff.r)+absf(diff.g)+absf(diff.b)
			count += 1
	return error*255./(count*3.)

func run() -> void:
	await open()
	if not is_instance_valid(bar): return
	bar.hide()
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	var state := Native.invoke("snapshot")
	compare_codes(state,"Initial")
	var w = map._weather
	check(w.visible and w.get_index()<map.border_layer.get_index(),"Weather behind borders/armies")
	var current: int = w.updates
	for i in 12: w.apply_snapshot(state)
	check(current==w.updates,"Unchanged snapshots reuse observation grid")
	await aim(COAST,14.)
	check(is_instance_valid(map._passage) and not map._passage._mist.visible and map._passage.visible,"No legacy haze, wildlife retained")
	check(not map.atmosphere_layer.material.get_shader_parameter("ambient_clouds"),"No duplicate mainland clouds")
	check(not map.background_layer._regions._terrain.get_shader_parameter("ambient_clouds"),"No duplicate island clouds")
	var game := Native.invoke_raw("save")
	map.set_weather_enabled(false)
	check(not w.visible and not w.is_processing(),"Disabled weather sleeps")
	for surface in [map.background_layer._regions._ocean,map.background_layer._regions._terrain]:
		surface.set_shader_parameter("preview_clock",15.)
	var source := await picture(0.)
	map.set_weather_enabled(true)
	check(w.visible and w.is_processing(),"Weather resumes")
	w.set_process(false)
	var lo := 1000.
	var hi := -1.
	var dry := 0.
	var wet := 0.
	var clear := 0
	for i in 72:
		var t := float(i*10)
		var frame := await picture(t)
		var change := difference(frame,source)
		if change<2.: clear+=1
		if change>hi:
			hi = change
			wet = t
		if change<lo:
			lo = change
			dry = t
	print("12 min, Nago 14x: clear samples ",clear,"/72  low=",lo," at ",dry,"  high=",hi," at ",wet)
	check(lo<2. and hi>10. and clear>=4 and clear<67,"Sunny intervals and substantial fronts")
	check(w._strength>.95,"Middle zoom is detailed")
	w.set_time(dry)
	await capture("Clear",COAST,14.)
	w.set_time(wet)
	await capture("PassingFront",COAST,14.)
	await capture("Maximum",COAST,24.)
	check(w._strength<=.18 and w._strength>0.,"Faint at maximum zoom")
	await capture("Local",COAST,6.2)
	await capture("Atlas",Vector2(1450,1550),.53)
	await capture("Mainland",Vector2(1215,1598),10.)
	map.set_map_mode("Trade goods")
	check(w._strength<.4,"Trade palette remains legible")
	map.set_map_mode("Political")
	check(Native.invoke_raw("save")==game,"Visual toggles do not affect gameplay or RNG")
	for i in 60:
		if int(state.day)>=32: break
		if not state.events.is_empty():
			var e: Dictionary = state.events[0]
			var option := 1 if e.type=="jp_choice" and not e.options[0].enabled else 0
			state = Native.invoke("event",{"option":option})
		else:
			state = Native.invoke("advance",{"days":32-int(state.day),"compact_snapshot":true})
		if not state.get("ok",false): break
	if check(state.get("ok",false) and int(state.day)>=32,"Compact snapshot February"):
		compare_codes(state,"February")
		w.apply_snapshot(state)
		w._process(.05)
		check(w.updates==current+1 and w._blend==0.,"New month cross-fades")
		for i in 36: w._process(.1)
		check(w._blend==1. and w.updates==current+1,"One update after transition")
	var toggle := Native.invoke("developer_option",{"option":"reveal_map","enabled":false})
	check(toggle.get("ok",false),"Fog enabled")
	var hidden := Native.invoke("snapshot")
	check("-" in hidden.get("weather_codes",""),"Unseen observations masked")
	compare_codes(hidden,"Fog")
	print("Japan weather ",checks," checks, ",faults," failures")
	quit(1 if faults else 0)
