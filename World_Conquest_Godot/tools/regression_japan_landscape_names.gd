extends SceneTree
## Real OpenGL/native campaign regression. From the game project:
## engine/Godot.exe --path . --script res://tools/regression_japan_landscape_names.gd -- --smoke
## Optional --output=FOLDER and --scratch=FOLDER; default user://landscape_qa.
## Starts a fresh in-memory JASH campaign; never writes scenario/save files.
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var failures: Array = []
var checks := 0
var out := "user://landscape_qa"
var scratch := ""
func _initialize() -> void:
	if DisplayServer.get_name()=="headless" or "--smoke" not in OS.get_cmdline_user_args():
		printerr("This rendering regression requires OpenGL and the --smoke user argument.")
		quit(2);return
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--output="): out = argument.trim_prefix("--output=")
		if argument.begins_with("--scratch="): scratch = argument.trim_prefix("--scratch=")
	if scratch.is_empty():scratch=out
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(out))
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(scratch))
	run.call_deferred()
func check(value: bool, message: String) -> void:
	checks += 1
	if not value: failures.append(message); printerr("FAIL ", message)
func settle() -> void:
	for frame in 6: await process_frame
	await RenderingServer.frame_post_draw
func image() -> Image:
	await RenderingServer.frame_post_draw
	return root.get_texture().get_image()
func run() -> void:
	root.content_scale_size = Vector2i(1280,760)
	root.size = Vector2i(1280,760)
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	app._show_setup(); await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id == "japan_1400":
			app.scenario_menu.select(i); app._setup_map_selected(i); break
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	check(str(app.state.get("player_tag", "")) == "JASH", "actual native Japan JASH campaign")
	check(app.state.get("developer", {}).get("reveal_map", false), "Japan starts with a revealed map")
	app._toggle_fog()
	await settle()
	check(not app.state.get("developer", {}).get("reveal_map", false), "enable fog before checking occlusion")
	app._pause_clock()
	app._clear_selection()
	app._choose_map_mode("Political")
	var map: Control = app.world_map
	var layer: Node2D = map.landscape_layer
	check(layer.active and layer.texture_loads == 4 and layer.base_texture != null, "actual continuous ground plus masked landscape materials loaded once")
	check(map.data.background==layer.base_texture and map.background_layer.landscape==layer.base_texture,"continuous base replaces the old Japanese background resource")
	var political_item: MeshInstance2D=map.political_layer.province_meshes[app.state.countries.JASH.capital]
	check(is_equal_approx(political_item.modulate.a,.38) and political_item.material.get_shader_parameter("natural_political"),"actual player political layer reveals the continuous ground through 38 percent paint")
	check(layer.river_mesh_builds == 1 and layer.river_count > 0, "actual vector rivers loaded once")
	check(map.political_layer.get_index() < layer.get_index() and layer.get_index() < map.border_layer.get_index() and layer.get_index() < map.fog_layer.get_index(), "correct fill landscape border highlight fog draw order")
	var cap: String = app.state.countries.JASH.capital
	map.focus_province(cap, 1.0); await settle()
	check(map.overlay_layer.static_labels.builds==0,"actual distant Japan start avoids province layout work")
	(await image()).save_png(out.path_join("Japan-taj-tavol.png"))
	map.focus_province(cap, 3.2); await settle()
	(await image()).save_png(scratch.path_join("Japan-regionalis-qa.png"))
	var baseline: Dictionary = layer.debug_stats()
	map.focus_province(cap,8.0);await settle()
	while map.overlay_layer._static_label_budget!=null:await process_frame
	await settle()
	(await image()).save_png(out.path_join("Japan-taj-kozel.png"))
	var detail_province := cap
	for id: String in map.data.province_ids:
		if map.data.provinces[id].get("name", "") == "Kameoka" and int(map.data.visibility.get(id, 0)) > 0:
			detail_province = id;break
	map.focus_province(detail_province,8.0);await settle()
	while map.overlay_layer._static_label_budget!=null:await process_frame
	await settle()
	check(map.overlay_layer.name_opacities().is_equal_approx(Vector2(0,.64)),"actual close political country name is fully absent and province opacity subtle")
	check(not map.overlay_layer.static_labels.drawn_records.is_empty(),"actual fitted close province names are drawn")
	check(map.overlay_layer.static_labels.font is SystemFont and "Georgia" in map.overlay_layer.static_labels.font.font_names,"province name metrics and actual draw use the same normal serif font")
	var name_blockers: Array[Rect2]=map.overlay_layer._name_blockers()
	for row: Dictionary in map.overlay_layer.static_labels.drawn_records:
		check(row.opacity<=.64 and not name_blockers.any(func(rect: Rect2):return rect.intersects(row.rect)),"subtle province name respects actual army ETA battle priority")
		check(row.pixel_size>=12 and row.pixel_size<=18,"actual province name uses12–18px screen text")
	(await image()).save_png(out.path_join("Japan-provincia-nevek.png"))
	map.show_country_names=false;map._refresh_overlay_options();await settle()
	check(map.overlay_layer.name_opacities()==Vector2.ZERO and map.overlay_layer.static_labels.drawn_records.is_empty(),"actual name toggle hides close province names")
	map.show_country_names=true;map._refresh_overlay_options()
	app._choose_map_mode("Ownership (polygons)");await settle()
	check(map.overlay_layer.name_opacities().is_equal_approx(Vector2(0,.64)) and not map.overlay_layer.static_labels.drawn_records.is_empty(),"actual Ownership close view uses the same subtle province names")
	app._choose_map_mode("Political");map.focus_province(cap,3.2);await settle()
	for mode in ["Trade goods", "Vegetation", "Areas", "Development", "Religion"]:
		app._choose_map_mode(mode); await settle()
		check(not layer.visible, "actual analytical mode remains unobstructed: " + mode)
	app._choose_map_mode("Terrain"); await settle()
	check(layer.visible, "Terrain mode retains geographical art")
	(await image()).save_png(scratch.path_join("Japan-terrain-qa.png"))
	app._choose_map_mode("Political"); await settle()
	check(layer.debug_stats() == baseline, "mode changes and camera do not reload textures or rebuild rivers")
	map.focus_province(cap, 1.0); await settle()
	check(map.overlay_layer.name_opacities()==Vector2(1,0) and map.overlay_layer.static_labels.drawn_records.is_empty(),"actual zoom-out restores country names and hides province names")
	var on: Image = await image()
	layer.visible = false; await settle()
	var off: Image = await image()
	var fog_samples := 0
	var unchanged := 0
	for id: String in map.data.visibility:
		if int(map.data.visibility[id]) != 0 or not map.data.centers.has(id): continue
		var point: Vector2 = map.world_to_screen(map.data.centers[id])
		if not Rect2(Vector2(15,15),map.size - Vector2(30,30)).has_point(point): continue
		var screen: Vector2i = Vector2i(map.get_global_transform_with_canvas() * point)
		if screen.x < 0 or screen.y < 0 or screen.x >= on.get_width() or screen.y >= on.get_height(): continue
		fog_samples += 1
		if on.get_pixelv(screen) == off.get_pixelv(screen): unchanged += 1
	check(fog_samples > 0 and fog_samples == unchanged, "unexplored fog completely covers the landscape pixels")
	layer.set_map_mode("Political")
	var report := {"checks":checks,"passed":failures.is_empty(),"failures":failures,"landscape":layer.debug_stats(),"fog_samples":fog_samples,"unchanged_fog_samples":unchanged,"native":Native.invoke("ping"),"gpu":RenderingServer.get_video_adapter_name(),"size":[root.size.x,root.size.y]}
	var file := FileAccess.open(scratch.path_join("landscape-runtime-qa.json"),FileAccess.WRITE)
	file.store_string(JSON.stringify(report,"\t"))
	print("LANDSCAPE_CAMPAIGN_QA ",JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)
