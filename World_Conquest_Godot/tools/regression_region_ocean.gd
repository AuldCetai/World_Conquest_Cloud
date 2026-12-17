extends "res://tools/japan_atlas_view.gd"
## Capture both seams from the real Japan map and measure open water only.
## Use -- --smoke --qa-output=ABSOLUTE_DIRECTORY for screenshots.
var output := ""
var faults := 0

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if DisplayServer.get_name()=="headless" or not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	if output.is_absolute_path(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func run() -> void:
	await open()
	bar.hide()
	map.set_display_options({"show_borders":false,"show_country_names":false,"show_armies":false})
	if map.data.modules.is_empty():
		quit(3)
		return
	await sample("Japan",Vector2(1020,1660),.21,17.)
	await sample("South",Vector2(1720,2400),.4,17.)
	await sample("West",Vector2(0,640),.7,62.)
	await sample("Corner",Vector2(0,2400),1.05,9.)
	await sample("Clouds",Vector2(1840,2400),1.3,36.)
	await sample("Strait",Vector2(180,2400),2.6,69.)
	await sample("Waves",Vector2(0,925),4.3,48.)
	await sample("Close",Vector2(205,2400),10.,15.)
	await sample("Okinawa",Vector2(-114,2896),8.,35.)
	show_politics(true)
	await sample("Political",Vector2(1020,1660),.21,17.)
	await sample("Sectors",Vector2(-350,3030),4.6,17.)
	show_politics(false)
	map.set_closeup(false)
	await sample("Classic",Vector2(0,780),.74,71.)
	print("Ocean test faults ",faults)
	quit(1 if faults else 0)

func sample(label: String, center: Vector2, z: float, clock: float) -> void:
	map._fitted = false
	map.zoom=z
	map.offset=map.size*.5 - center*z
	map._apply_camera()
	map.atmosphere_layer.set_wave_preview(true,clock)
	for surface in [map.background_layer._regions._ocean,map.background_layer._regions._terrain]:
		surface.set_shader_parameter("preview_clock",clock)
	for i in 4: await process_frame
	await RenderingServer.frame_post_draw
	var frame := root.get_texture().get_image()
	if output.is_absolute_path() and frame.save_png(output.path_join(label+".png"))!=OK:
		faults+=1
	if label in ["Japan","Political"]:
		check_water(frame,label,true,0.,30.,1260.)
		check_water(frame,label,false,2400.,940.,2940.)
	elif label in ["West","Waves","Classic"]:
		check_water(frame,label,true,0.,center.y-340./z,center.y+340./z)
	elif label in ["South","Clouds"]:
		check_water(frame,label,false,2400.,center.x-580./z,center.x+580./z)
	if label == "Political":
		check_water(frame,label,true,500.,2470.,3180.)
		check_water(frame,label,false,2400.,-860.,-60.)

# Compare the join with nearby open water. A moving cloud may make a few
# adjacent pixels very different, so measure an entire unobstructed stretch.
func check_water(frame: Image, label: String, vertical: bool, edge: float, start: float, end: float) -> void:
	var axis := 0 if vertical else 1
	var pixel_scale: Vector2 = Vector2(frame.get_size())/map.size
	var at := roundi((map.offset[axis]+edge*map.zoom)*pixel_scale[axis])
	var a := roundi((map.offset[1-axis]+start*map.zoom)*pixel_scale[1-axis])
	var b := roundi((map.offset[1-axis]+end*map.zoom)*pixel_scale[1-axis])
	if at<10 or a<0 or at+10>=frame.get_size()[axis] or b>frame.get_size()[1-axis] or b-a<100:
		push_error("Camera missed the water sample in "+label)
		faults+=1
		return
	var across := Vector2i.RIGHT if vertical else Vector2i.DOWN
	var seam := 0.
	var local := 0.
	for i in range(a,b):
		var point := Vector2i(at,i) if vertical else Vector2i(i,at)
		for offset in [-9,-6,-3,0,3,6,9]:
			var q: Vector2i = point+across*int(offset)
			var delta := frame.get_pixelv(q)-frame.get_pixelv(q-across)
			var distance := (absf(delta.r)+absf(delta.g)+absf(delta.b))*85.
			if offset==0: seam+=distance
			else: local+=distance/6.
	seam/=b-a
	local/=b-a
	print(label," ", "west" if vertical else "south"," mean edge difference %.2f, nearby %.2f"%[seam,local])
	if seam > local*1.6 + .8: faults+=1
