extends SceneTree

const Picker = preload("res://ui/nation_picker.gd")
const SIZES := {"japan_1400":34, "north_america":12, "world_1400":223}
var app: Control
var failures := PackedStringArray()

func _initialize() -> void:
	verify.call_deferred()

func check(ok: bool, description: String) -> void:
	if not ok:
		failures.append(description)
		printerr("FAIL ", description)

func open_picker(id: String) -> Control:
	app._show_setup("res://data/scenarios/%s/map.json" % id)
	app._open_nation_picker()
	await process_frame
	return app._nation_picker_dialog.find_child("NationSelectionMap", true, false).get_parent()

func verify() -> void:
	var catalog := {"countries":{}, "provinces":{}}
	for tag: String in ["Playable", "Disabled", "Landless", "Water", "Impassable", "Neutral", "NEU"]:
		catalog.countries[tag] = {"name":tag, "playable":tag != "Disabled"}
		if tag != "Landless":
			catalog.provinces[tag] = {"owner":tag, "habitable":true, "water":tag == "Water", "impassable":tag == "Impassable"}
	check(Picker.playable_tags(catalog) == ["Playable"], "Only playable nations with selectable land appear")
	app = preload("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	for id: String in SIZES:
		var picker := await open_picker(id)
		check(picker.zoom == (1.0 if id == "japan_1400" else 4.0), id + " opens at its intended scale")
		check(picker.country_tags.size() == SIZES[id] and picker.country_list.item_count == SIZES[id], id + " lists every playable nation")
		check(picker.texture != null and picker.picks != null and picker.preview.border_scope == "country_exterior", id + " has updated preview and pick map")
		if id == "japan_1400":
			picker._layout_labels()
			var boxes: Array[Rect2] = []
			var labeled := {}
			for row: Dictionary in picker.atlas_labels.labels:
				check(row.title == picker.catalog.countries[row.tag].short_name, "Map uses the country's own name")
				check(not labeled.has(row.tag) and picker._owner_at(row.anchor) == row.tag, "Unique land anchor for " + row.tag)
				check(Rect2(Vector2.ZERO, picker.map.size).encloses(row.box), "Visible label " + row.tag)
				for other in boxes:
					check(not other.intersects(row.box), "Labels do not overlap near " + row.tag)
				boxes.append(row.box)
				labeled[row.tag] = true
				check(picker.choose_at(row.box.get_center()) == row.tag and picker.selected == row.tag, "Click label " + row.tag)
			check(labeled.size() == SIZES[id], "All 34 Japanese names are visible together")
			picker.zoom = 10.0
			picker.select_nation("JASH")
			picker._layout_labels()
			check(picker.atlas_labels.provinces.size() > 2, "Close zoom shows province names around Kyoto")
			for row: Dictionary in picker.atlas_labels.provinces:
				check(picker._province_id_at(row.box.get_center()) == row.id, "Province name is on its own land")
				check(picker.choose_at(row.box.get_center()) == picker.catalog.provinces[row.id].owner, "Province name selects its owner")
			for row: Dictionary in picker.atlas_labels.labels:
				check(not row.callout, "Close-up country names are printed directly on land")
			picker.zoom = 1.0
			picker._layout_labels()
			check(picker.atlas_labels.provinces.is_empty(), "Zooming back out clears province names")
		else:
			check(picker.atlas_labels == null, id + " uses its existing map display")
		for tag: String in picker.country_tags:
			check(picker.select_nation(tag) and picker.selected == tag and not picker.play.disabled, id + " selects " + tag)
			if picker.preview.country_points.has(tag):
				var point: Array = picker.preview.country_points[tag]
				var uv := Vector2(point[0], point[1])
				picker.center = uv
				var rect: Rect2 = picker.map_rect()
				check(picker.choose_at(rect.position + uv * rect.size) == tag, id + " map hit " + tag)
		# Both axes need to be pannable for the cursor to stay anchored.
		picker.zoom = 4.0
		picker.center = Vector2(0.5, 0.5)
		var cursor: Vector2 = picker.map.size * Vector2(0.42, 0.56)
		var before: Rect2 = picker.map_rect()
		picker.zoom_at(cursor, 1.2)
		var after: Rect2 = picker.map_rect()
		check(((cursor - before.position) / before.size).is_equal_approx((cursor - after.position) / after.size), id + " wheel zoom holds the cursor anchor")
		picker.zoom_at(picker.map.size / 2.0, 100.0)
		check(picker.zoom == (24.0 if id == "japan_1400" else 16.0), id + " zoom limit")
		picker.zoom_at(picker.map.size / 2.0, 0.0001)
		check(picker.zoom == 1.0, id + " can fit the whole map")
		check(picker.choose_at(Vector2(-1, 10)).is_empty(), id + " rejects out-of-view clicks")
		picker.country_search.text_changed.emit("no such country 001")
		check(picker.country_list.disabled and picker.country_list.item_count == 0, id + " handles empty search")
		picker.country_search.text_changed.emit("")
		check(picker.country_list.item_count == SIZES[id], id + " restores the catalog")

	var old: Control = app._nation_picker_dialog.find_child("NationSelectionMap", true, false).get_parent()
	var old_window: AcceptDialog = app._nation_picker_dialog
	app._open_nation_picker()
	check(app._nation_picker_dialog == old_window, "Repeated open reuses the picker")
	var japan_index := -1
	for index in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(index).id == "japan_1400":
			japan_index = index
			break
	app.scenario_menu.select(japan_index)
	app._setup_map_selected(japan_index)
	old.nation_chosen.emit("CLEV")
	check(not old_window.visible and app.state.is_empty(), "Map change rejects a late selection from the previous picker")

	for choice: Array in [["japan_1400", "JROK"], ["world_1400", "CLEV"]]:
		var picker := await open_picker(choice[0])
		picker.country_search.text_changed.emit(choice[1].to_lower())
		check(picker.country_list.item_count == 1, "Exact country tag is searchable")
		picker.country_list.item_selected.emit(0)
		picker.play.pressed.emit()
		var deadline := Time.get_ticks_msec() + 20000
		while app.state.get("player_tag") != choice[1] and Time.get_ticks_msec() < deadline:
			await process_frame
		check(app.state.get("id") == choice[0] and app.state.get("player_tag") == choice[1] and not app.selected_province.is_empty(), "Launch " + str(choice))
		check(not is_instance_valid(app._nation_picker_dialog), "Starting a campaign closes its picker")
		if choice[0] == "japan_1400":
			var edited: Dictionary = app.map_catalog.duplicate()
			edited.configuration = {"schema":1}
			edited.render_edges = [[0, 0, 1, 1, app.selected_province, ""]]
			var restored := preload("res://map/map_data.gd").new()
			check(restored.load_files(app.current_scenario.map, app.current_scenario.polygons, false, edited), "Older editor metadata loads")
			check(not restored.border_rows.is_empty() and restored.border_rows == app.world_map.data.border_rows,
				"Older editor configurations draw current shared borders")
	print("PASS nation picker" if failures.is_empty() else "FAIL nation picker")
	app.free()
	quit(0 if failures.is_empty() else 1)
