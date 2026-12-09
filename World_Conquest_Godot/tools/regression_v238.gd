extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
var failures: Array = []
var checks := 0

func _initialize() -> void: call_deferred("verify")

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)

func verify() -> void:
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await process_frame
	var scenario: Dictionary = Native.read_json("res://data/scenarios/index.json").scenarios.filter(func(entry): return entry.id == "japan_1400")[0]
	check(app.start_campaign(scenario, "JASH"), "campaign starts")
	await process_frame
	await process_frame
	var selector: OptionButton = app.mapmode_menu
	var bar: HBoxContainer = selector.get_parent()
	check(bar.name == "BottomBar" and selector.get_index() == 0, "selector is first in bottom bar")
	check(is_equal_approx(selector.global_position.x, bar.global_position.x), "selector is left aligned")
	check(selector.global_position.y >= app.world_map.global_position.y + app.world_map.size.y, "bottom bar is below map")
	app._choose_map_mode("Areas")
	check(selector.get_item_text(selector.selected) == "Areas" and app.world_map.overlay_layer.label_mode == "Areas", "mapmode selection stays synchronized")
	app._message("Status text remains beside the selector.")
	check(app.notice.get_parent() == bar and app.notice.global_position.x >= selector.global_position.x + selector.size.x, "status text follows selector without overlap")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v238_bottom_bar.png")
	print("PASS " if failures.is_empty() else "FAIL ", checks, " bottom-bar checks; ", failures)
	quit(0 if failures.is_empty() else 1)
