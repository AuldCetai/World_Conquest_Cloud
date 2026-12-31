extends SceneTree
## Disposable presentation fixture. No campaign or player preferences are saved.
const CHART := "res://data/scenarios/japan_1400/campaign_frontier.json"
const INDEX := "res://data/regions/frontier/merchant_passages.json"
var failures := 0
var checks := 0

func check(ok: bool, message: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",message)

func _initialize() -> void:
	run.call_deferred()

func run() -> void:
	var data := preload("res://map/map_data.gd").new()
	data.scenario = JSON.parse_string(FileAccess.get_file_as_string(CHART))
	var index: Array = JSON.parse_string(FileAccess.get_file_as_string(INDEX))
	var layer := preload("res://map/merchant_seaways.gd").new()
	root.add_child(layer)
	layer.setup(data)
	check(layer.routes.size()==index.size() and index.size()>=107,"All historic passages loaded")
	if failures>0:
		quit(1)
		return
	var current := -1
	var local := -1
	var first := -1
	var second := -1
	for i in index.size():
		var passage: Dictionary = index[i]
		var route: Dictionary = layer.routes[i]
		var markets := [passage.origin,passage.destination]
		markets.sort()
		var pair := "" if markets[0]==markets[1] else "|".join(markets)
		check(route.id==passage.id and route["from"]==passage["from"] and route.to==passage.to and route.pair==pair,"Index matches "+str(passage.id))
		if route.id=="pasai": current = i
		if route.id=="riau": local = i
		if route.id=="taiwan_strait": first = i
		if route.id=="fujian": second = i
	check(first>=0 and second>=0,"Both Fujian crossings present")
	check(current>=0 and local>=0,"Melaka routes present")
	if failures>0:
		quit(1)
		return
	var ports := {}
	for i in [current,local]:
		for id in [layer.routes[i]["from"],layer.routes[i].to]:
			ports[id] = 1
	for cell in layer.seas: data.visibility[cell] = 2
	var key: String = layer.routes[current].pair
	layer.refresh(data,ports,true)
	check(layer.open_routes==1 and layer._status.get_pixel(local,1).r>0.5,"Local coasters independent of export market")
	data.historic_lanes[key] = 1.0
	layer.refresh(data,ports,false)
	check(layer.open_routes==2 and layer.trading_routes==0,"Open passage without a merchant")
	var ready := layer._status.get_pixel(current,1).r
	data.historic_lanes[key] = 2.0
	layer.refresh(data,ports,false)
	check(layer.trading_routes==1 and layer._status.get_pixel(current,1).r>ready,"Merchant starts trading")
	layer.set_view(1.0,"Markets")
	layer.set_motion_enabled(false)
	check(not layer.fleet.visible and layer.ribbons.visible and layer.trading_routes==1,"Motion setting preserves trade and chart")
	layer.set_motion_enabled(true)
	check(layer.fleet.visible,"Resume convoy animation")
	data.visibility[layer.seas[1]] = 0
	layer.refresh(data,ports,true)
	check(layer._status.get_pixel(1,0).r==0.0 and layer._status.get_pixel(0,0).r==0.0,"Hidden water stays hidden")
	ports.erase(layer.routes[current]["from"])
	layer.refresh(data,ports,false)
	check(layer.open_routes==1 and layer.trading_routes==0,"Harbor loss closes a passage")
	ports[layer.routes[current]["from"]] = 1
	data.historic_lanes.clear()
	layer.refresh(data,ports,false)
	check(layer._status.get_pixel(current,1).r==0.0,"Closed trade stays closed after restoring a port")
	# Visible Harbor levels remain unchanged during occupation. The observer
	# receives a separate closure for the affected physical passage.
	ports.clear()
	for i in [first,second]:
		for id in [layer.routes[i]["from"],layer.routes[i].to]:
			ports[id] = 1
	data.historic_lanes = {"fuzhou|naha":2}
	layer.refresh(data,ports,false)
	check(layer.trading_routes==2,"A trading market can have two operating crossings")
	data.historic_lanes["!JPN-000683|JPN-003360"] = 0
	layer.refresh(data,ports,false)
	check(layer.trading_routes==1 and layer._status.get_pixel(first,1).r==0.0 and layer._status.get_pixel(second,1).r==1.0,"Only the visible open alternate carries traffic")
	data.historic_lanes.erase("fuzhou|naha")
	layer.refresh(data,ports,false)
	check(layer.trading_routes==0 and layer._status.get_pixel(first,1).r==0.0,"Hidden alternate cannot reactivate occupied crossing")
	data.historic_lanes = {"fuzhou|naha":2}
	layer.refresh(data,ports,false)
	check(layer.trading_routes==2 and layer._status.get_pixel(first,1).r==1.0,"Restored crossings resume without rebuilding the fleet")
	# Native map deltas distinguish a zero-valued closure from removing a
	# closure. Rebuilding the new frame must leave the acknowledged base intact.
	var prior := {"historic_lanes":{"fuzhou|naha":2}}
	var delta := {"map_delta":{"historic_lanes":{"!JPN-000683|JPN-003360":0}}}
	var native_api = preload("res://ui/native_campaign.gd")
	native_api.prepare_patches(delta,prior)
	data.historic_lanes = delta.historic_lanes
	layer.refresh(data,ports,false)
	check(layer.trading_routes==1 and prior.historic_lanes.size()==1,"Sparse patch preserves zero-valued closure and old frame")
	var reopen := {"map_delta":{"historic_lanes":{"!JPN-000683|JPN-003360":null}}}
	native_api.prepare_patches(reopen,delta)
	data.historic_lanes = reopen.historic_lanes
	layer.refresh(data,ports,false)
	check(layer.trading_routes==2 and delta.historic_lanes.size()==2,"Null patch clears the closure alone")

	# Toggle every logical lane, physical berth and sight cell without recreating
	# a single mesh or track texture. Keep only the test observer's copy mutable.
	var fleet: MultiMesh = layer.fleet.multimesh
	var surface: Mesh = layer.ribbons.mesh
	var tracks: Texture2D = layer.fleet.material.get_shader_parameter("tracks")
	var records := {}
	var physical := {}
	var locals := 0
	ports.clear()
	data.historic_lanes = {}
	for row: Dictionary in layer.routes:
		for id in [row["from"],row.to]:
			ports[id] = 1
			physical[id] = int(physical.get(id,0))+1
		if row.pair.is_empty():
			locals += 1
		else:
			records[row.pair] = int(records.get(row.pair,0))+1
			data.historic_lanes[row.pair] = 2
	for cell in layer.seas: data.visibility[cell] = 2
	layer.refresh(data,ports,true)
	check(layer.open_routes==index.size() and layer.trading_routes==index.size()-locals,"All surveyed and local crossings available")
	check(tracks.get_width()==1024 and tracks.get_height()==index.size()*2,"Two timed tracks per passage")
	var start := Time.get_ticks_usec()
	var clean := true
	for market in records:
		data.historic_lanes[market] = 1
		layer.refresh(data,ports,false)
		clean = clean and layer.trading_routes==index.size()-locals-int(records[market])
		data.historic_lanes[market] = 2
	check(clean,"Every market downgrade retires exactly its laden carriers")
	clean = true
	for id in physical:
		ports.erase(id)
		layer.refresh(data,ports,false)
		clean = clean and layer.open_routes==index.size()-int(physical[id])
		ports[id] = 1
	check(clean,"Every single harbor closure affects exactly its physical passages")
	clean = true
	for i in range(1,layer.seas.size()):
		data.visibility[layer.seas[i]] = 1
		layer.refresh(data,ports,true)
		for j in layer.seas.size():
			var expected := 0.0 if (j==0 or j==i) else 1.0
			clean = clean and layer._status.get_pixel(j,0).r==expected
		data.visibility[layer.seas[i]] = 2
	check(clean,"Every explored-only sight cell darkens independently and resets the outer-water guard")
	layer.refresh(data,ports,true)
	var elapsed := Time.get_ticks_usec()-start
	start = Time.get_ticks_usec()
	for i in 2000: layer.refresh(data,ports,false)
	var cached := Time.get_ticks_usec()-start
	print("Fleet fixture ",records.size()," pairs, ",physical.size()," ports, ",layer.seas.size()-1," sight cells, ",fleet.instance_count," hull slots. Changed sweep ",elapsed," us, 2000 cached calls ",cached," us")
	ports.clear()
	layer.refresh(data,ports,false)
	check(not layer.visible and layer.open_routes==0 and layer.trading_routes==0,"All ports lost or fogged hides both layers")
	for i in 32:
		layer.set_motion_enabled(i%2==0)
		layer.set_view(0.1+float(i)*0.7,"Trade goods" if i%2==0 else "Political")
	check(fleet==layer.fleet.multimesh and surface==layer.ribbons.mesh and tracks==layer.fleet.material.get_shader_parameter("tracks"),"Changing sight, orders, zoom and display keeps the retained GPU resources")
	if DisplayServer.get_name()!="headless":
		await rendered(layer,data,current)
	layer.queue_free()
	await process_frame
	print("Monsoon seaways ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)

func pixels(layer,seconds: float) -> PackedByteArray:
	layer.set_preview_clock(seconds)
	await process_frame
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image().get_data()

func rendered(layer,data,current: int) -> void:
	# Use an isolated passage and the actual GPU clock override. Compare the
	# complete viewport against a closed baseline to detect orphaned geometry.
	root.size = Vector2i(640,360)
	var route: Dictionary = layer.routes[current]
	var ports := {}
	ports[route["from"]] = 1
	ports[route.to] = 1
	data.historic_lanes = {}
	layer.set_motion_enabled(true)
	layer.set_view(0.52,"Markets")
	layer.scale = Vector2.ONE*0.52
	var chart: Image = layer.fleet.material.get_shader_parameter("tracks").get_image()
	var pixel := chart.get_pixel(512,current*2)
	layer.position = Vector2(320,180)-Vector2(pixel.r,pixel.g)*0.52
	layer.refresh(data,ports,true)
	var blank := await pixels(layer,0.0)
	data.historic_lanes[route.pair]=2
	layer.refresh(data,ports,false)
	var first := await pixels(layer,0.0)
	var second := await pixels(layer,7.0)
	check(first!=blank and first!=second,"GPU chart animates while visible")
	layer.ribbons.visible = false
	var boats := await pixels(layer,0.0)
	var moved := await pixels(layer,7.0)
	check(boats!=blank and boats!=moved,"Ships move independently of the lane texture")
	layer.ribbons.visible = true
	layer.set_motion_enabled(false)
	var still := await pixels(layer,0.0)
	var later := await pixels(layer,7.0)
	check(still!=blank and still==later,"Disabled motion preserves exact static chart pixels")
	layer.set_motion_enabled(true)
	for cell in layer.seas: data.visibility[cell] = 1
	layer.refresh(data,ports,true)
	var dark := await pixels(layer,7.0)
	check(dark==blank,"Explored-only water suppresses every rendered hull, wake and ribbon")
	# At close zoom a viewport wholly inside one fogged water cell must
	# remain dark even when neighbouring seas and both ports are visible.
	layer.scale = Vector2.ONE*9.0
	layer.set_view(9.0,"Trade goods")
	layer.position = Vector2(320,180)-Vector2(pixel.r,pixel.g)*9.0
	for cell in layer.seas: data.visibility[cell] = 2
	layer.refresh(data,ports,true)
	var lit := await pixels(layer,3.0)
	var middle: String = layer.seas[roundi(pixel.a)]
	data.visibility[middle] = 0
	layer.refresh(data,ports,true)
	var hidden := await pixels(layer,3.0)
	check(lit!=blank and hidden==blank,"One unknown sea cell suppresses all traffic inside its boundaries")
	data.visibility[middle] = 2
	layer.refresh(data,ports,true)
	var again := await pixels(layer,3.0)
	check(again==lit,"Sight restored at the same clock recovers identical pixels")
	data.historic_lanes.clear()
	layer.refresh(data,ports,false)
	var closed := await pixels(layer,3.0)
	check(closed==blank,"A lane closure instantly retires the rendered geometry at close zoom")
