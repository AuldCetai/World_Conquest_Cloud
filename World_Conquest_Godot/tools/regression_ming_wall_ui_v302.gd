extends "res://tools/regression_frontier.gd"
## Exercise the presentation against the actual district geometry. Combat and
## visibility filtering are independently covered by the native regression.
func run() -> void:
	var chart:=WCMapData.new()
	if not check(chart.load_files("res://data/scenarios/japan_1400/campaign_frontier.json","res://data/scenarios/japan_1400/polygons_current.json",false),"Chart loads"):
		printerr(chart.errors)
		quit(1)
		return
	var layer:=preload("res://map/ming_heritage.gd").new()
	root.add_child(layer)
	layer.configure(chart)
	check(layer.gates.size()==14,"All surveyed passes retained")
	var ratings:={}
	for id:String in chart.provinces:
		if chart.provinces[id].has("ming_wall"):
			ratings[id]=int(chart.provinces[id].ming_wall.gate)
			chart.visibility[id]=2
	check(ratings.size()==95,"All frontier districts retained")
	var zoom:=12.
	for name:String in ["Jiayu Pass","Juyong Pass","Liaoxi Watch"]:
		var gate:Dictionary=layer.gates[name]
		var at:=Vector2(gate.at[0],gate.at[1])
		layer.set_camera(zoom,Vector2(SIZE)*.5-at*zoom,Vector2(SIZE),"Political")
		layer.apply_state({"date":{"year":1400},"ming_wall_ratings":ratings})
		await settle()
		check(layer._towers.any(func(t:Dictionary):return t.pid==gate.pid and t.kind==2),"Early guarded gate in "+name)
		check(layer._patrols.is_empty(),"No early curtain in "+name)
		var early:=layer._towers.size()
		var later:=ratings.duplicate()
		for pid:String in later:later[pid]+=1
		layer.apply_state({"date":{"year":1436},"ming_wall_ratings":later})
		await settle()
		check(layer._patrols.is_empty()==(name!="Liaoxi Watch"),"First eastern works in "+name)
		layer.apply_state({"date":{"year":1465}})
		await settle()
		check(not layer._patrols.is_empty(),"Section patrols in "+name)
		layer.apply_state({"date":{"year":1522}})
		await settle()
		check(layer._wall_phase==3,"Reinforcement phase in "+name)
		layer.apply_state({"date":{"year":1567}})
		await settle()
		check(layer._wall_phase==4 and layer._towers.size()>early,"Later defenses in "+name)
		layer.apply_state({"ming_wall_ratings":{}})
		await settle()
		check(layer._patrols.is_empty() and layer._towers.is_empty(),"Removed posts hide patrols and towers in "+name)
	print("Wall UI ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
