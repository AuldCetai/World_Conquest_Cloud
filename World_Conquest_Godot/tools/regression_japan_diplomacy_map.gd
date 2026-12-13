extends SceneTree
## Run with --script res://tools/regression_japan_diplomacy_map.gd -- --smoke [--qa-output=<folder>].
const Native = preload("res://ui/native_campaign.gd")
# Two foreign neighbours of the Ashikaga capital, Kyoto.
const KAMEOKA := "JPN-000599"
const OTSU := "JPN-000519"
var app: Control
var output := ""
var errors := 0
var checks := 0

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if "--smoke" not in OS.get_cmdline_user_args():
		quit(2)
		return
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	verify.call_deferred()

func check(ok: bool, message: String) -> bool:
	checks += 1
	if not ok:
		printerr("FAIL ", message)
		errors += 1
	return ok

func settle() -> void:
	for frame in 7: await process_frame

func capture(title: String) -> void:
	await settle()
	if output.is_empty() or DisplayServer.get_name() == "headless": return
	await RenderingServer.frame_post_draw
	check(root.get_texture().get_image().save_png(output.path_join(title + ".png")) == OK, title)

func map_click(province: String) -> void:
	# Exercise hit testing and the same press/release sequence as a map click,
	# including selection through the army marker in the player's capital.
	var map = app.world_map
	map.focus_province(province, 3.8)
	await settle()
	var point: Vector2 = map.world_to_screen(map.data.centers[province])
	if not check(map.get_province_at_screen(point) == province, "Map hit test " + province): return
	for down in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = down
		event.position = point
		map._gui_input(event)
	await settle()

func showing(tag: String) -> bool:
	var dock = app._diplomacy_dock
	if not check(is_instance_valid(dock) and dock.is_visible_in_tree(), "Dock open for " + tag): return false
	check(dock.target == tag, "Correct owner " + tag)
	check(dock.picker.selected >= 0 and dock.picker.get_item_metadata(dock.picker.selected) == tag, "Picker follows " + tag)
	return true

func check_layout() -> void:
	var dock: Control = app._diplomacy_dock
	var frame := app.get_global_rect().grow(1)
	check(frame.encloses(app._quick_bar.get_global_rect()), "Quick bar fits at %d" % root.size.x)
	check(frame.encloses(dock.get_global_rect()), "Dock fits at %d" % root.size.x)
	check(not dock.get_global_rect().intersects(app.minimap.get_global_rect()), "Minimap remains visible")
	check(not app.sidebar.is_visible_in_tree() and not app._army_sidebar.is_visible_in_tree(), "No competing inspector")
	for control in dock.content.find_children("*", "Button", true, false):
		if not control.is_visible_in_tree(): continue
		# Vertical scrolling is allowed, but every button must fit horizontally.
		var rect: Rect2 = control.get_global_rect()
		check(rect.position.x >= dock.global_position.x - 1 and rect.end.x <= dock.get_global_rect().end.x + 1, "Button fits " + control.name)

func verify() -> void:
	root.content_scale_size = Vector2i(1400, 900)
	root.size = root.content_scale_size
	app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle()
	if not check(app.has_method("_show_setup"), "Campaign UI loads"):
		quit(1)
		return
	app._show_setup()
	await settle()
	for i in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(i).id == "japan_1400":
			app.scenario_menu.select(i)
			app._setup_map_selected(i)
			break
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle()
	for i in 18:
		if app.state.events.is_empty(): break
		if is_instance_valid(app.event_dialog): app._event_answer(0)
		else: app._render_state(Native.invoke("event", {"option": 0}))
		await settle()
	app._pause_clock()
	var shortcut: Button = app._quick_bar.get_node_or_null("diplomacy")
	if not check(is_instance_valid(shortcut) and shortcut.is_visible_in_tree(), "Diplomacy shortcut"):
		quit(1)
		return
	var capital: String = app.state.countries.JASH.capital
	var armies: Array = app.state.armies.duplicate(true)
	var before := Native.invoke("diplomacy", {"country": "JHOS"})
	var gold: float = app.state.countries.JASH.treasury
	check(not app._province_diplomacy.is_visible_in_tree(), "No foreign action in own capital")
	app.world_map.province_selected.emit(KAMEOKA)
	await settle()
	app.world_map.focus_province(KAMEOKA, 3.8)
	check(app._province_diplomacy.is_visible_in_tree() and not app._province_diplomacy.disabled, "Foreign province has a diplomacy button")
	await capture("01-foreign-province")
	app._province_diplomacy.pressed.emit()
	await settle()
	if not showing("JHOS"):
		quit(1)
		return
	check_layout()
	await capture("02-diplomacy")
	var panel: Control = app._diplomacy_dock
	var offer: Button = panel.find_child("alliance",true,false)
	if check(is_instance_valid(offer), "Alliance terms available"):
		var actual_chance: float = panel._last.treaties.alliance.chance
		panel._last.treaties.alliance.chance = 0.0001 + actual_chance
		offer.get_node("Caption/Outcome").text = "Stale"
		panel.refresh()
		check(offer == panel.find_child("alliance",true,false), "Live quote keeps the focused button")
		check(offer.get_node("Caption/Outcome").text != "Stale" and panel._last.treaties.alliance.chance == actual_chance,"Live quote reflects the simulation")
	panel._toggles[1].pressed.emit()
	await settle()
	check(panel.find_child("Mission_improve_relations",true,false).is_visible_in_tree(),"Influence shows active missions")
	await capture("06-influence")
	panel._toggles[2].pressed.emit()
	await settle()
	check(panel.find_child("PrepareWar",true,false).is_visible_in_tree(),"War group is accessible")
	await capture("07-claims")
	panel._toggles[0].pressed.emit()
	await map_click(OTSU)
	if not showing("JROK"):
		quit(1)
		return
	await map_click(capital)
	if not showing("JASH"):
		quit(1)
		return
	check(app._diplomacy_dock.find_child("improve_relations", true, false) == null, "No self treaty")
	await capture("03-own-clan")
	panel._search.text = "hosok"
	panel._search.text_changed.emit("hosok")
	check(panel._rows.JHOS.visible and not panel._rows.JROK.visible,"Search by partial clan name")
	var listed: Button = panel._rows.JHOS
	for entry: Dictionary in panel._last.clans:
		if entry.tag == "JHOS": entry.opinion += 1
	listed.text = "Stale"
	panel.refresh()
	check(panel._rows.JHOS == listed and listed.text != "Stale" and listed.visible and not panel._rows.JROK.visible, "Opinion update keeps the filtered roster")
	panel._search.clear()
	panel._sort.select(1)
	panel._sort.item_selected.emit(1)
	var scores := {}
	for item: Dictionary in panel._last.clans: scores[item.tag]=item.opinion
	var last := -999
	for row: Button in panel._list.get_children():
		var opinion := int(scores[panel._rows.find_key(row)])
		check(last <= opinion,"Worst opinion first")
		last = opinion
	panel._sort.select(0)
	panel._sort.item_selected.emit(0)
	var picker: OptionButton = app._diplomacy_dock.picker
	for i in picker.item_count:
		if picker.get_item_metadata(i) == "JHOS":
			picker.select(i)
			picker.item_selected.emit(i)
			break
	await settle()
	if not showing("JHOS"):
		quit(1)
		return
	app.world_map.province_selected.emit("")
	for id: String in app.state.territory_owner:
		if app.state.territory_owner[id] == "Neutral":
			app.world_map.province_selected.emit(id)
			break
	await settle()
	if not showing("JHOS"):
		quit(1)
		return
	check(armies == app.state.armies, "Changing targets does not move armies")
	check(gold == app.state.countries.JASH.treasury and before == Native.invoke("diplomacy", {"country": "JHOS"}), "Changing targets issues no diplomatic order")
	shortcut.pressed.emit()
	await settle()
	check(not is_instance_valid(app._diplomacy_dock), "Shortcut toggles the dock off")
	app.world_map.province_selected.emit(KAMEOKA)
	await settle()
	shortcut.pressed.emit()
	await settle()
	if not showing("JHOS"):
		quit(1)
		return
	root.content_scale_size = Vector2i(1280, 720)
	root.size = root.content_scale_size
	await settle()
	check_layout()
	await capture("04-compact")
	var gift: Button = app._diplomacy_dock.find_child("improve_relations", true, false)
	if check(is_instance_valid(gift) and not gift.disabled, "Diplomatic gift available"):
		gift.pressed.emit()
		await settle()
		var after := Native.invoke("diplomacy", {"country": "JHOS"})
		check(after.their_opinion.score > before.their_opinion.score, "Gift changes opinion for the selected clan")
		check(app._diplomacy_dock._last.their_opinion == after.their_opinion, "Dock refreshes after a diplomatic action")
	app._close_diplomacy_dock()
	await settle()
	app._diplomacy("JHOS")
	await settle()
	app.world_map.province_selected.emit(OTSU)
	await settle()
	check(is_instance_valid(app._nation_panel) and app._nation_panel.target == "JROK", "Nation Management diplomacy also follows map clicks")
	check(not is_instance_valid(app._diplomacy_dock), "No duplicate diplomacy surfaces")
	app._close_diplomacy()
	await settle()
	await check_campaign_orders()
	print("Japan map diplomacy ", checks, " checks, ", errors, " errors")
	quit(1 if errors else 0)

func check_campaign_orders() -> void:
	app.world_map.province_selected.emit(KAMEOKA)
	var hotkey := preload("res://ui/keybindings.gd").event_for(KEY_F11)
	hotkey.pressed = true
	app._unhandled_key_input(hotkey)
	await settle()
	if not showing("JHOS"): return
	var dock: Control = app._diplomacy_dock
	var known: int = app.state.visibility[KAMEOKA]
	app.state.visibility[KAMEOKA] = 0
	check(app._known_clan(KAMEOKA).is_empty(), "Unknown owners stay hidden")
	app.state.visibility[KAMEOKA] = known
	var controller: String = app.state.territory_controller[KAMEOKA]
	app.state.territory_controller[KAMEOKA] = "JASH"
	check(app._known_clan(KAMEOKA)=="JHOS", "Occupation does not replace the owner")
	app.state.territory_controller[KAMEOKA] = controller
	dock._toggles[1].pressed.emit()
	await settle()
	var envoy: Button = dock.find_child("Mission_improve_relations",true,false)
	if check(is_instance_valid(envoy) and not envoy.disabled, "Merchant envoy offered"):
		envoy.pressed.emit()
		await settle()
		envoy = dock.find_child("Mission_improve_relations",true,false)
		if check(envoy.get_node("Caption/Outcome").text=="Recall" and envoy.is_visible_in_tree() and dock._last.envoy.days > 0, "Active envoy with countdown"):
			var days := int(dock._last.envoy.days)
			app._render_state(Native.invoke("advance",{"days":1,"compact_snapshot":true}))
			await settle()
			check(envoy == dock.find_child("Mission_improve_relations",true,false), "Daily update preserves the envoy action")
			envoy = dock.find_child("Mission_improve_relations",true,false)
			check(envoy.get_node("Caption/Price").text == "%d d left" % (days-1), "Live envoy countdown")
			envoy.pressed.emit()
			await settle()
			envoy = dock.find_child("Mission_improve_relations",true,false)
			check(envoy.get_node("Caption/Outcome").text!="Recall" and not dock._last.envoy.has("id"),"Envoy recalled")
	dock._toggles[2].pressed.emit()
	await settle()
	var prepare: Button = dock.find_child("PrepareWar",true,false)
	if not check(prepare != null,"War preparation exists"): return
	prepare.pressed.emit()
	await settle()
	check(not app._at_war_with("JHOS"),"Preview alone does not declare war")
	var confirm: Button = app.find_child("ConfirmDeclaration",true,false)
	if not check(confirm != null and not confirm.disabled,"War goal available"): return
	confirm.pressed.emit()
	await settle()
	if not check(app._at_war_with("JHOS"),"Declaration reaches target"): return
	check(not is_instance_valid(confirm),"Declaration closes after confirmation")
	check(dock.find_child("alliance",true,false)==null and dock.find_child("Mission_undermine_fort",true,false)!=null, "War missions replace peacetime actions")
	check(dock.find_child("WarSummary",true,false)!=null and dock.find_child("WhitePeace",true,false)!=null, "War summary and white peace")
	await capture("05-war")
	var peace: Button = dock.find_child("NegotiatePeace",true,false)
	if not check(peace != null, "Peace action exists"): return
	peace.pressed.emit()
	await settle()
	check(app._peace_target=="JHOS" and is_instance_valid(app._peace_dialog) and not is_instance_valid(app._diplomacy_dock), "Peace replaces diplomacy and keeps the selected clan")
	app._close_peace()
	await settle()
