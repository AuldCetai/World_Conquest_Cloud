extends SceneTree
## Actual GPU shader probe. Isolated terrain fill, not whole-game performance.
const SIZE:=Vector2i(1280,720)
const ROOT:="res://Assets/terrain/frontier_sources/"
var output:=""
var phase:="before"
var variation := -1.0
var continuity_checks := false
var camera: Camera2D
var quad: Polygon2D
var data: Dictionary
var textures: Dictionary={}
func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--output="):output=arg.trim_prefix("--output=")
		if arg.begins_with("--phase="):phase=arg.trim_prefix("--phase=")
		if arg.begins_with("--variation="):variation=float(arg.trim_prefix("--variation="))
		if arg=="--continuity":continuity_checks=true
	if not output.is_absolute_path() or DisplayServer.get_name()=="headless":
		printerr("Actual display and --output=<absolute directory> required");quit(2);return
	run.call_deferred()
func texture(path: String) -> Texture2D:
	if textures.has(path):return textures[path]
	var image:=Image.load_from_file(ProjectSettings.globalize_path(path))
	if path.ends_with("/glades.png"):
		image.convert(Image.FORMAT_R8)
	else:
		image.generate_mipmaps()
	textures[path]=ImageTexture.create_from_image(image)
	return textures[path]
func run() -> void:
	DirAccess.make_dir_recursive_absolute(output)
	root.mode=Window.MODE_WINDOWED;root.size=SIZE
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	Engine.max_fps=0
	data=JSON.parse_string(FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json"))
	var stage:=Node2D.new();root.add_child(stage)
	camera=Camera2D.new();stage.add_child(camera)
	quad=Polygon2D.new();stage.add_child(quad)
	var cases:=[{"name":"lena","tag":"XSAK","zoom":2.5},{"name":"vitim","tag":"XEVK","zoom":2.5},{"name":"baikal","tag":"XBAI","zoom":1.5},{"name":"steppe","tag":"XNYU","zoom":2.0},{"name":"south_control","tag":"VDAI","zoom":2.0}]
	var samples:={}
	for entry: Dictionary in cases:
		var place: Dictionary=data.provinces[data.countries[entry.tag].capital]
		for summer: bool in [false,true]:
			if entry.name=="south_control" and summer:continue
			var sheet:="vietnam" if entry.name=="south_control" else "north"
			var bounds: Array=[]
			for module: Dictionary in data.region_modules:
				for chart: Dictionary in module.get("charts",[]):
					if chart.id==sheet:bounds=chart.focus
			var mat:=ShaderMaterial.new();mat.shader=load("res://map/frontier_relief.gdshader")
			for pair: Array in [["relief",ROOT+sheet+"_relief.png"],["paper","res://Assets/terrain/sea_sky_noise.png"],["branches",ROOT+"larch.png"],["glades",ROOT+"glades.png"],["canopy","res://Assets/terrain/forest_topdown_tile.png"],["fields","res://Assets/terrain/fields_topdown_tile.png"]]:mat.set_shader_parameter(pair[0],texture(pair[1]))
			mat.set_shader_parameter("origin",Vector2(bounds[0],bounds[1]))
			mat.set_shader_parameter("span",1.5 if sheet=="vietnam" else 4.5)
			mat.set_shader_parameter("northern",sheet=="north")
			if variation>=0.:mat.set_shader_parameter("siberian_macro_variation",variation)
			mat.set_shader_parameter("winter",.23 if summer else 1.)
			quad.material=mat
			var center:=Vector2(place.x,place.y);var half: Vector2=Vector2(SIZE)/float(entry.zoom)
			quad.polygon=PackedVector2Array([center-half,center+Vector2(half.x,-half.y),center+half,center+Vector2(-half.x,half.y)])
			camera.position=center;camera.zoom=Vector2.ONE*entry.zoom
			for i in 45:await process_frame
			var intervals:=[]
			var prior:=Time.get_ticks_usec()
			for i in 600:
				await RenderingServer.frame_post_draw
				var now:=Time.get_ticks_usec();intervals.append((now-prior)*.001);prior=now
			intervals.sort()
			var key: String=entry.name+("_july" if summer else "_january")
			var image:=root.get_texture().get_image()
			image.save_png(output.path_join(phase+"_"+key+".png"))
			if variation>0. and key=="lena_july":
				await RenderingServer.frame_post_draw
				root.get_texture().get_image().save_png(output.path_join(phase+"_"+key+"_repeat.png"))
			samples[key]={"median_ms":(intervals[299]+intervals[300])*.5,"p95_ms":intervals[569],"draw_calls":Performance.get_monitor(Performance.RENDER_TOTAL_DRAW_CALLS_IN_FRAME),"texture_bytes":Performance.get_monitor(Performance.RENDER_TEXTURE_MEM_USED)}
			if continuity_checks and key=="lena_july":
				await check_continuity(stage,mat,center,half)
	var file:=FileAccess.open(output.path_join(phase+"_frames.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify({"scope":"Isolated 1280x720 actual terrain shader; 45 warmup + 600 presented-frame intervals per case; vsync disabled. Production R8 clearings. No simulation, UI, clipping, fog or other map layers.","samples":samples},"  "))
	print("PASS terrain GPU probe ",phase," ",samples.size()," cases")
	quit(0)

func capture(name: String) -> void:
	for i in 3: await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output.path_join(name+".png"))

func check_continuity(stage: Node2D, mat: ShaderMaterial, center: Vector2, half: Vector2) -> void:
	# Split the same world into neighbouring draw meshes, without changing its field.
	quad.hide()
	var tiles:=Node2D.new();stage.add_child(tiles)
	for y in 3:
		for x in 3:
			var a:=center-half+Vector2(x,y)*half*(2./3.)
			var b:=a+half*(2./3.)
			var tile:=Polygon2D.new();tile.material=mat
			tile.polygon=PackedVector2Array([a,Vector2(b.x,a.y),b,Vector2(a.x,b.y)])
			tiles.add_child(tile)
	await capture("neighbour_meshes")
	tiles.queue_free();quad.show()
	camera.position=center+Vector2(64.,0.)
	camera.force_update_scroll()
	await capture("panned_lena_july")
	camera.position=center
	camera.force_update_scroll()
	var pan_pixels:=roundi(64.*camera.zoom.x*root.get_stretch_transform().x.length())
	var meta:=FileAccess.open(output.path_join("continuity.json"),FileAccess.WRITE)
	meta.store_string(JSON.stringify({"pan_world_units":64,"pan_pixels":pan_pixels,"window_size":[root.size.x,root.size.y]}))
	# The real road/settlement reservation mask, not a synthetic road geometry.
	var mask_shader:=Shader.new()
	mask_shader.code=FileAccess.get_file_as_string("res://map/frontier_relief.gdshader").replace("COLOR=vec4(clamp(soil,vec3(.035),vec3(.96)),1.);","COLOR=vec4(vec3(step(.10,texture(glades,(p+vec2(7600.,5580.))/vec2(20160.,7488.)).r)),1.);")
	mat.shader=mask_shader
	await capture("protected_mask")
	mat.shader=load("res://map/frontier_relief.gdshader")
	# Fully reserved land must retain the old shader output at every pixel.
	var reserved:=Image.create(2,2,false,Image.FORMAT_R8);reserved.fill(Color.WHITE)
	mat.set_shader_parameter("glades",ImageTexture.create_from_image(reserved))
	mat.set_shader_parameter("siberian_macro_variation",0.)
	await capture("reserved_before")
	mat.set_shader_parameter("siberian_macro_variation",1.)
	await capture("reserved_after")
	mat.set_shader_parameter("glades",texture(ROOT+"glades.png"))
