extends SceneTree
## No campaign or DLL needed. Exercises production cards and battle renderers.
const Command = preload("res://ui/battle_command.gd")
const Board = preload("res://ui/battle_board.gd")
const Army = preload("res://ui/army_inspector.gd")
const BattlePanel = preload("res://ui/battle_panel.gd")
class Host extends Control:
	var map_catalog := {"countries":{"A":{"short_name":"Ashikaga"}, "B":{"short_name":"Hosokawa"}}, "provinces":{}}
	func _texture(_path: String) -> Texture2D: return null

var errors := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, message: String) -> void:
	if ok: return
	errors += 1
	printerr("FAIL ", message)

func run() -> void:
	var host := Host.new()
	root.add_child(host)
	host.size = Vector2(1024, 720)
	var container := VBoxContainer.new()
	host.add_child(container)
	container.size.x = 354
	var career := {"xp":33,"rank":2,"rank_name":"Commander","base_xp":18,"next_xp":50,"trait_index":2,
		"trait_name":"Evergreen","trait_effect":"5% less morale damage from attacks","preferred_name":"Prepared bombardment",
		"preferred":"bombard","preference_weight":2,"battles":2,"wins":1,"days":18,"resistance_pct":1.5}
	var card := Command.add_card(container,career)
	var parts: Dictionary = card.get_meta("parts")
	for i in 8:
		var icon := Command.emblem(i)
		check(icon != null and icon.get_width() > 200 and icon.get_height() > 200, "Emblem available")
		check(icon == Command.emblem(i), "Texture cache")
	await process_frame
	await process_frame
	check(card.size.x <= 354 and card.size.y <= 95, "Narrow command record fits")
	check(parts.progress.value == 15 and parts.progress.max_value == 32, "Relative XP for rank")
	check(card.tooltip_text.contains("Evergreen") and card.tooltip_text.contains("1.5%"), "Trait and rank effect")
	Command.refresh(card, {})
	check(not card.visible, "Hide missing commander")
	var board := Board.new()
	host.add_child(board)
	var public_side := {"unknown":true, "tags":["A"], "observation":{"source":"Field scouts","low":500,"high":999,"morale":"Steady"}}
	var report := {"public_only":true, "battle":{"combat_mode":"japan_phases","sides":[public_side,{"unknown":true,"tags":["B"]}],"history":[]}}
	board.update_report(host,report)
	await process_frame
	await process_frame
	check(board.phased and board.custom_minimum_size.y < 230, "Compact spectator board")
	var known := {"general_name":"General 1","jp_command":career, "stratagem":"bombard","tags":["A"], "skills":{"shock":3}}
	board.update_report(host,{"battle":{"combat_mode":"japan_phases","sides":[known,{"tags":["B"]}],"phase":"Shock"}})
	await process_frame
	await process_frame
	check(board.custom_minimum_size.y > 400, "Combat board restored")
	print("Japan command UI checks completed, failures ", errors)
	host.free()
	quit(0 if not errors else 1)
