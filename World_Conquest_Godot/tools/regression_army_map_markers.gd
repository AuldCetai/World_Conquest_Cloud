extends SceneTree
## Run with the real GL renderer (not --headless), e.g.:
## Godot.exe --path game --script res://tools/regression_army_map_markers.gd -- --smoke
## Fixtures edit an in-memory copy of a real campaign save, never game assets.

const Native = preload("res://ui/native_campaign.gd")
const Overlay = preload("res://map/overlay_layer.gd")
const PLAYER := "JASH"
const ENEMY := "JHOS"
const HOME := "JPN-000632"
const FRIEND := "JPN-000633"
const FRONT := "JPN-000599"
const NEXT := "JPN-000389"
const OWN := "qa-moving"
const GUARD := "qa-guard"
const INCOMING_A := "qa-incoming-a"
const INCOMING_B := "qa-incoming-b"

var app: Control
var overlay: Control
var checks := 0
var failures: Array[String] = []
var base: Dictionary
var template: Dictionary
var images: Array[String] = []
var output_dir := "user://army_map_markers_qa"

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--qa-output="):
			output_dir = argument.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	call_deferred("run_checks")

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func settle() -> void:
	for frame in 5:
		await process_frame
	if DisplayServer.get_name() != "headless":
		await RenderingServer.frame_post_draw

func finish() -> void:
	var report := {"ok": failures.is_empty(), "checks": checks, "failures": failures, "images": images,
		"renderer": RenderingServer.get_video_adapter_name(), "display": DisplayServer.get_name(),
		"native": Native.invoke("ping"), "native_dll_sha256": FileAccess.get_sha256("res://bin/world_conquest.dll")}
	var file := FileAccess.open(output_dir.path_join("army-map-markers-qa.json"), FileAccess.WRITE)
	if file != null:
		file.store_string(JSON.stringify(report, "\t"))
	print("%s %d army-map marker checks; %s" % ["PASS" if failures.is_empty() else "FAIL", checks, failures])
	quit(0 if failures.is_empty() else 1)

func army(id: String) -> Dictionary:
	for row: Dictionary in app.state.get("armies", []):
		if str(row.get("id", "")) == id:
			return row
	return {}

func card(id: String) -> Dictionary:
	for row: Dictionary in overlay.army_markers.records:
		if str(row.get("id", "")) == id:
			return row
	return {}

func forecast(province: String) -> Dictionary:
	for row: Dictionary in overlay.army_markers.forecasts:
		if str(row.get("province", "")) == province:
			return row
	return {}

func spawn(world: Dictionary, id: String, owner: String, province: String) -> void:
	var item: Dictionary = template.duplicate(true)
	item.army_id = id
	item.name = id
	item.owner = owner
	item.province = province
	item.status = "stationed"
	for key: String in ["movement", "reinforce_army", "reinforce_retry_day", "general_id", "routed_from", "merged_into"]:
		item.erase(key)
	for index in item.regiments.size():
		item.regiments[index].regiment_id = "%s-reg-%d" % [id, index]
	world.military.armies[id] = item

func fixture() -> Dictionary:
	var world: Dictionary = base.duplicate(true)
	world.events.pending = []
	world.military.armies = {}
	world.nation.assignments = {}
	world.developer = {"reveal_map": true, "reveal_information": false, "accept_player_peace": true}
	world.countries[PLAYER].prestige = 100.0
	spawn(world, OWN, PLAYER, HOME)
	spawn(world, GUARD, PLAYER, HOME)
	spawn(world, INCOMING_A, ENEMY, FRONT)
	spawn(world, INCOMING_B, ENEMY, FRONT)
	return world

func set_leg(world: Dictionary, id: String, source: String, target: String, duration: int = 10) -> void:
	var item: Dictionary = world.military.armies[id]
	item.status = "moving"
	item.province = source
	item.movement = {"source": source, "target": target, "departure_day": 1,
		"arrival_day": 1 + duration, "travel_days": duration, "route": []}

func native_json(value: Variant) -> Variant:
	# Godot's JSON parser represents native integer clocks as floats. Restore
	# whole-number JSON types before sending an edited fixture to strict load.
	if value is float:
		var number := float(value)
		return int(number) if is_finite(number) and number == floorf(number) and absf(number) < 9007199254740992.0 else number
	if value is Dictionary:
		var result: Dictionary = {}
		for key: Variant in value:
			result[key] = native_json(value[key])
		return result
	if value is Array:
		var result: Array = []
		for item: Variant in value:
			result.append(native_json(item))
		return result
	return value

func load_world(world: Dictionary) -> bool:
	var input: Dictionary = app.rule_data.duplicate(true)
	var serializable: Dictionary = native_json(world)
	# JSON Variant cannot retain uint64 RNG seeds above 2^53 exactly. These
	# isolated fixtures use explicit small seeds; no unrelated RNG is tested.
	serializable.people.rng_state = 247123
	serializable.world_systems.rng = 244
	serializable.events.rng = 235
	serializable.military.current_day = serializable.day
	input.save_json = JSON.stringify({"format": "world-conquest-godot-1", "state": serializable})
	# Match the same regional modules as the campaign that produced this save.
	input.map_json = FileAccess.get_file_as_string(app.current_scenario.map)
	var response := Native.invoke("load", input)
	check(response.get("ok", false), "controlled native save loads: " + str(response.get("message", "")))
	if not response.get("ok", false):
		return false
	app._render_state(response)
	app._pause_clock()
	await settle()
	return true

func refresh() -> void:
	app._render_state(Native.invoke("snapshot"))
	await settle()

func capture(name: String) -> void:
	if DisplayServer.get_name() == "headless":
		return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	var path := output_dir.path_join("army-map-%s-full.png" % name)
	check(image != null and not image.is_empty(), "real renderer produces a nonempty frame: " + name)
	if image == null or image.is_empty():
		return
	image.save_png(path)
	images.append(ProjectSettings.globalize_path(path))
	var region := Rect2i()
	for row: Dictionary in overlay.army_markers.records:
		var rect: Rect2 = row.hit_rect
		var origin: Vector2 = overlay.get_global_transform() * rect.position
		var bounds := Rect2i(Vector2i(origin.floor()), Vector2i(rect.size.ceil()))
		region = bounds if not region.has_area() else region.merge(bounds)
	if region.has_area():
		region = region.grow(72).intersection(Rect2i(Vector2i.ZERO, image.get_size()))
		var crop := output_dir.path_join("army-map-%s-detail.png" % name)
		image.get_region(region).save_png(crop)
		images.append(ProjectSettings.globalize_path(crop))

func pixels_at(point: Vector2) -> PackedByteArray:
	var image := root.get_texture().get_image()
	var global_point: Vector2 = overlay.get_global_transform() * point
	var bounds := Rect2i(Vector2i(global_point.floor()) - Vector2i(16, 16), Vector2i(32, 32))
	return image.get_region(bounds.intersection(Rect2i(Vector2i.ZERO, image.get_size()))).get_data()

func verify_contact_sprite() -> void:
	var contacts := 0
	for marker: Dictionary in overlay.tactical_records:
		if marker.get("kind") == "contact" and marker.get("province") == HOME:
			contacts += 1
	check(contacts == 1 and overlay.army_markers.forecasts.size() == 1, "native contact and the one destination sword are both deduplicated")
	# Black-box draw check: without army cards hiding the old sprite location,
	# adding the legacy contact input must not paint a second contact symbol.
	# Supply a vivid in-memory sentinel even if the unused asset is not loaded.
	var had_contact: bool = overlay.sprite_cache.has("contact")
	var former_contact: Variant = overlay.sprite_cache.get("contact")
	var sentinel := Image.create(16, 16, false, Image.FORMAT_RGBA8)
	sentinel.fill(Color.MAGENTA)
	overlay.sprite_cache["contact"] = ImageTexture.create_from_image(sentinel)
	var saved: Array = overlay.tactical_records.duplicate(true)
	var without: Array = []
	for marker: Dictionary in saved:
		if marker.get("kind") != "contact":
			without.append(marker)
	overlay.show_armies = false
	overlay.army_markers.invalidate()
	overlay.tactical_records = without
	overlay.queue_redraw()
	await settle()
	var old_contact_point: Vector2 = app.world_map.world_to_screen(app.world_map.data.centers[HOME]) + Vector2(0, 14)
	var before := pixels_at(old_contact_point)
	overlay.tactical_records = saved
	overlay.queue_redraw()
	await settle()
	check(before == pixels_at(old_contact_point), "real pixel comparison proves legacy contact inputs do not draw a duplicate sword sprite")
	if had_contact:
		overlay.sprite_cache["contact"] = former_contact
	else:
		overlay.sprite_cache.erase("contact")
	overlay.show_armies = true
	overlay.army_markers.invalidate()
	overlay.queue_redraw()
	await settle()

func run_checks() -> void:
	check(DisplayServer.get_name() != "headless", "actual map drawing uses a real renderer")
	if DisplayServer.get_name() == "headless":
		finish()
		return
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	# Events are outside this fixture's scope and must not interrupt a day step.
	app.rule_data.event_rules_json = JSON.stringify({"secret_objectives": [], "global_events": [], "player_events": []})
	var entry: Dictionary = {}
	for candidate: Dictionary in app.scenarios:
		if candidate.get("id") == "japan_1400":
			entry = candidate
	var started: bool = app.start_campaign(entry, PLAYER)
	check(started, "real Japan campaign starts")
	if not started:
		finish()
		return
	if is_instance_valid(app.setup_window):
		app.setup_window.hide()
	app._pause_clock()
	base = Native.invoke("save").get("state", {})
	for item: Dictionary in base.get("military", {}).get("armies", {}).values():
		if item.get("owner") == PLAYER and not item.get("regiments", []).is_empty():
			template = item
			break
	check(not template.is_empty(), "native campaign supplies valid regiments for the fixture")
	if template.is_empty():
		finish()
		return
	overlay = app.world_map.overlay_layer
	check(overlay.get("army_markers") != null, "new map marker renderer is installed")
	if overlay.get("army_markers") == null:
		finish()
		return
	var two := Overlay.smooth_route(PackedVector2Array([Vector2.ZERO, Vector2(100, 0)]))
	check(two.size() == 13 and two[0] == Vector2.ZERO and two[-1] == Vector2(100, 0) and absf(two[6].y) > 0.1, "legacy two-point route remains a curved 13-point line with fixed endpoints")
	var cornered := Overlay.smooth_route(PackedVector2Array([Vector2.ZERO, Vector2(50, 0), Vector2(50, 50)]))
	check(cornered.size() > 3 and cornered[0] == Vector2.ZERO and cornered[-1] == Vector2(50, 50) and not Vector2(50, 0) in cornered, "legacy multi-leg route still rounds corners and preserves endpoints")
	await verify_marker_flow()
	app.queue_free()
	await settle()
	finish()

func verify_marker_flow() -> void:
	var world := fixture()
	if not await load_world(world):
		return
	app.world_map.focus_province(HOME, 1.0)
	await settle()
	var own := card(OWN)
	var guard := card(GUARD)
	check(not own.is_empty() and not guard.is_empty(), "real draw produces both co-located army cards")
	if own.is_empty() or guard.is_empty():
		return
	check(own.body_rect.size.y >= 27.9 and own.hit_rect.size.x >= 82.0, "default army cards have larger readable dimensions and hit widths")
	check(own.hit_rect.encloses(own.body_rect.grow(2.9)), "hit area includes enlarged body padding")
	check(not own.body_rect.intersects(guard.body_rect), "co-located armies have separate visible cards")
	check(not own.body_rect.has_point(own.anchor) and not guard.body_rect.has_point(guard.anchor), "live army labels leave the city and position anchors visible")
	check(overlay.pick_army(own.body_rect.get_center()) == OWN and overlay.pick_army(guard.body_rect.get_center()) == GUARD, "each co-located army center picks its own ID")
	var padded_point: Vector2 = own.body_rect.position + Vector2(own.body_rect.size.x + 2.0, own.body_rect.size.y * 0.5)
	check(overlay.pick_army(padded_point) == OWN, "enlarged hit padding is actually clickable")
	check(app.world_map.armies_in_box(Rect2(padded_point, Vector2.ONE)).has(OWN), "drag selection uses the enlarged army hit footprint")
	var click_point: Vector2 = own.body_rect.get_center() + Vector2(0, own.body_rect.size.y * 0.40)
	for pressed: bool in [true, false]:
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		click.pressed = pressed
		click.position = click_point
		app.world_map._gui_input(click)
	await settle()
	check(app.selected_army == OWN and card(OWN).get("selected", false), "real mouse press/release on the larger card selects the army")
	app.world_map.focus_province(HOME, 0.35)
	await settle()
	check(card(OWN).body_rect.size.y >= 20.0, "zooming out keeps a usable minimum card height")
	check(overlay.pick_army(card(OWN).body_rect.get_center()) == OWN, "zoomed-out hit geometry follows the visible card")
	app.world_map.focus_province(HOME, 16.0)
	await settle()
	check(card(OWN).body_rect.size.y <= 34.0 and card(OWN).body_rect.size.y >= 28.0, "zoomed-in card size is bounded")
	app.world_map.focus_province(HOME, 2.3)
	var move := Native.invoke("move", {"army": OWN, "province": FRIEND})
	check(move.get("ok", false), "native army accepts a real legal neighboring move")
	await refresh()
	var moving := army(OWN)
	check(moving.has("travel"), "native snapshot exposes movement presentation data")
	if not moving.has("travel"):
		return
	var travel: Dictionary = moving.travel
	check(float(travel.progress) == 0.0 and int(travel.days_remaining) > 0, "native departure progress and ETA begin correctly")
	var departing := card(OWN)
	check(not str(departing.eta_text).is_empty() and departing.eta_rect.has_area(), "departure has a visible ETA label")
	check(departing.hit_rect.encloses(departing.eta_rect), "ETA label is part of the clickable army target")
	var before_progress := float(travel.progress)
	var before_days := int(travel.days_remaining)
	var advanced := Native.invoke("advance", {"days": 1})
	check(advanced.get("ok", false), "native day advancement succeeds")
	app._render_state(advanced)
	await settle()
	moving = army(OWN)
	travel = moving.get("travel", {})
	check(not travel.is_empty() and float(travel.get("progress", 0.0)) > before_progress and int(travel.get("days_remaining", -1)) == before_days - 1, "real day tick advances progress and reduces ETA")
	var mid := card(OWN)
	check(absf(float(mid.progress) - float(travel.get("progress", -1.0))) < 0.00001, "drawn progress uses the native snapshot fraction")
	check(mid.route_points.size() > 2 and mid.progress_points.size() >= 2, "curved movement route has a rendered progress prefix")
	check(mid.progress_points[-1].distance_to(mid.progress_points[0]) > 0.1, "progress prefix has nonzero visible length after a day")
	check(mid.progress_points[-1].distance_to(mid.anchor) < 0.01, "progress bar ends at the actual moving army anchor")
	check(not mid.body_rect.has_point(mid.anchor) and not mid.eta_rect.has_point(mid.anchor), "moving card and ETA do not obscure the route progress head")
	check(mid.anchor.distance_to(departing.anchor) > 0.1, "army card moves along its route rather than remaining at departure")
	await capture("friendly-progress")
	var path: PackedVector2Array = overlay.marches.between(HOME, FRIEND)
	check(path.size() > 2 and path.size() == mid.route_points.size(), "road march follows the exact baked point count")
	var reverse: PackedVector2Array = overlay.marches.between(FRIEND, HOME)
	reverse.reverse()
	check(path == reverse, "the return leg retraces the same road")
	var error := 0.0
	for i in mini(path.size(), mid.route_points.size()):
		error = maxf(error, app.world_map.world_to_screen(path[i]).distance_to(mid.route_points[i]))
	check(error < .005, "every movement point follows the rendered road at the current zoom")
	var native_progress := float(mid.progress)
	app._set_clock_level(1)
	app._run_clock()
	await create_timer(.24).timeout
	await settle()
	var moving_anchor: Vector2 = card(OWN).anchor
	var fraction := float(card(OWN).progress)
	check(fraction > native_progress and fraction < native_progress + (1.-native_progress)/float(travel.leg_days_remaining), "live banner moves smoothly between daily simulation snapshots")
	check(overlay.pick_army(card(OWN).body_rect.get_center()) == OWN, "moving banner remains clickable")
	app._pause_clock()
	await settle()
	var paused_anchor: Vector2 = card(OWN).anchor
	await create_timer(.15).timeout
	await settle()
	check(paused_anchor.distance_to(card(OWN).anchor) < .005 and paused_anchor.distance_to(moving_anchor) < 1., "pausing freezes the moving banner in place")
	app._run_clock()
	await create_timer(.16).timeout
	await settle()
	check(float(card(OWN).progress) > fraction, "resuming continues the march without resetting to departure")
	app._pause_clock()
	# Two observed enemies approach a stationary defender simultaneously.
	world = fixture()
	set_leg(world, OWN, HOME, FRIEND)
	set_leg(world, INCOMING_A, FRONT, HOME)
	set_leg(world, INCOMING_B, FRONT, HOME)
	world.day = 4
	if not await load_world(world):
		return
	var war := Native.invoke("declare_war", {"country": ENEMY, "casus_belli": "no_cb"})
	check(war.get("ok", false), "fixture hostility is established by the native war command")
	await refresh()
	app.world_map.focus_province(HOME, 3.2)
	await settle()
	var incoming := forecast(HOME)
	check(not incoming.is_empty(), "visible incoming armies produce a destination sword marker")
	if not incoming.is_empty():
		var ids: Array = incoming.get("army_ids", [])
		check(ids.has(INCOMING_A) and ids.has(INCOMING_B) and ids.size() == 2, "one destination sword aggregates both incoming army IDs")
		var home_point: Vector2 = app.world_map.world_to_screen(app.world_map.data.centers[HOME])
		check(incoming.position.distance_to(home_point) <= 55.0, "sword is drawn at the battle destination")
		var clear_sword := true
		for row: Dictionary in overlay.army_markers.records:
			if row.hit_rect.intersects(incoming.rect):
				clear_sword = false
		check(clear_sword, "destination sword stays clear of actual army and ETA hit rectangles")
	for id: String in [INCOMING_A, INCOMING_B]:
		var enemy := army(id)
		check(enemy.get("travel", {}).get("expected_battle_target") == HOME, "native forecast targets the defended destination: " + id)
		check(card(id).get("forecast_target") == HOME, "drawn forecast follows the observed native target: " + id)
		check(absf(float(enemy.get("travel", {}).get("progress", -1.0)) - 0.3) < 0.00001 and int(enemy.get("travel", {}).get("days_remaining", -1)) == 7, "mid-leg fixture uses a coherent native clock: " + id)
		check(not enemy.get("known_strength", true) and str(card(id).get("caption", "")) == "??", "enemy card preserves hidden troop strength: " + id)
	check(not card(INCOMING_A).body_rect.intersects(card(INCOMING_B).body_rect), "simultaneous moving enemies remain visually separated")
	check(overlay.pick_army(card(INCOMING_A).body_rect.get_center()) == INCOMING_A and overlay.pick_army(card(INCOMING_B).body_rect.get_center()) == INCOMING_B, "both simultaneous incoming army cards remain independently selectable")
	await verify_contact_sprite()
	await capture("incoming-sword")
	var stopped := Native.invoke("stop_move", {"army": OWN})
	check(stopped.get("ok", false), "native move cancellation succeeds before the lock point")
	await refresh()
	check(not army(OWN).has("travel"), "stopped army loses native travel metadata")
	check(card(OWN).route_points.is_empty() and str(card(OWN).eta_text).is_empty() and str(card(OWN).forecast_target).is_empty(), "cancellation clears the retained route, ETA and future-battle state")
	# A legacy stationary army may retain obsolete movement fields in its save.
	world = Native.invoke("save").state
	world.military.armies[INCOMING_A].status = "stationed"
	world.military.armies[INCOMING_B].status = "stationed"
	if not await load_world(world):
		return
	check(not army(INCOMING_A).has("travel") and not army(INCOMING_B).has("travel"), "stationary stale movement cannot create travel presentation data")
	check(forecast(HOME).is_empty(), "stale enemy movement removes the previously retained sword marker")
	check(card(INCOMING_A).route_points.is_empty() and str(card(INCOMING_A).eta_text).is_empty(), "stale legacy movement has neither a route nor an ETA on the map")
	world = fixture()
	set_leg(world, OWN, HOME, FRIEND)
	world.military.armies[OWN].movement.route = [NEXT]
	world.day = 4
	if not await load_world(world):
		return
	travel = army(OWN).get("travel", {})
	check(travel.get("route", []).size() == 3 and int(travel.get("days_remaining", 0)) > int(travel.get("leg_days_remaining", 0)), "multi-leg native ETA includes the known continuation")
	check(str(card(OWN).eta_text).begins_with("~"), "multi-leg ETA is visibly marked as an estimate")
	var next_point: Vector2 = overlay.army_location(NEXT)
	check(card(OWN).route_points[-1].distance_to(next_point) < 0.01, "multi-leg map route reaches the actual final destination")
	world = fixture()
	set_leg(world, OWN, HOME, FRIEND)
	world.military.armies[OWN].status = "returning"
	world.day = 4
	if not await load_world(world):
		return
	check(army(OWN).get("travel", {}).get("returning", false), "returning army is explicitly identified by the native adapter")
	check(card(OWN).route_points.size() > 1 and not str(card(OWN).eta_text).is_empty(), "returning army keeps its valid route and ETA")
	world.military.armies[OWN].movement.route_cancelled = true
	world.military.armies[OWN].movement.route = [NEXT]
	if not await load_world(world):
		return
	var return_point: Vector2 = overlay.army_location(FRIEND)
	check(army(OWN).get("travel", {}).get("route_cancelled", false) and card(OWN).route_points[-1].distance_to(return_point) < 0.01, "cancelled returning route shows its current leg without resurrecting future waypoints")
	world.military.armies[OWN].status = "engaged"
	if not await load_world(world):
		return
	check(army(OWN).get("travel", {}).get("paused", false) and army(OWN).travel.get("days_remaining") == null, "paused combat movement exposes no invented numeric ETA")
	check(str(card(OWN).eta_text) == "Ⅱ" or str(card(OWN).eta_text).to_lower().contains("pause"), "paused movement is labeled clearly on the rendered card")
	check(card(OWN).anchor.distance_to(overlay._point(army(OWN).province)) < .01, "engaged army uses the battle province centre")
	check(card(OWN).route_points.is_empty(), "a battle suspends the road overlay")
	world = fixture()
	set_leg(world, OWN, HOME, FRIEND)
	world.day = 10
	if not await load_world(world):
		return
	advanced = Native.invoke("advance", {"days": 1})
	app._render_state(advanced)
	await settle()
	check(army(OWN).get("province") == FRIEND and not army(OWN).has("travel"), "real final-day advancement lands the army at its destination")
	check(card(OWN).route_points.is_empty() and str(card(OWN).eta_text).is_empty(), "arrival clears the route and ETA immediately")
	await capture("arrived")
	if not await load_world(base):
		return
	check(card(OWN).is_empty() and card(INCOMING_A).is_empty() and forecast(HOME).is_empty(), "loading another state removes old army cards and sword markers")
