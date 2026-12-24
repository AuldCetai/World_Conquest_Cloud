extends SceneTree
const Native = preload("res://ui/native_campaign.gd")
const Style = preload("res://ui/economy_style.gd")
var checks := 0
var failures := 0
func check(ok: bool, label: String) -> void:
	checks += 1
	print("PASS " if ok else "FAIL ", label)
	if not ok: failures += 1
func frames(n: int = 12) -> void:
	for i in n: await process_frame
func _initialize() -> void:
	create_timer(240).timeout.connect(func(): printerr("FAIL GUI validation timed out"); quit(1))
	run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows = true
	root.size = Vector2i(1600, 900)
	root.content_scale_size = root.size
	check(Native.invoke("ping").get("port_revision") == 280, "Production native revision")
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await frames(25)
	app._show_setup("japan_1400")
	await frames()
	check(app.recommended_continents.tab_count == 5 and app.recommended_continents.get_tab_title(3) == "Americas", "Unified Americas selector")
	var north := Button.new(); north.set_meta("continent", "North America"); app.recommended_flags.add_child(north)
	var south := Button.new(); south.set_meta("continent", "South America"); app.recommended_flags.add_child(south)
	app._filter_recommended_continent(3)
	check(north.visible and south.visible, "Both American continents share one selection category")
	north.queue_free(); south.queue_free()
	app.recommended_continents.current_tab = 0
	var entry: Dictionary = {}
	for e: Dictionary in app.scenarios:
		if e.id == "japan_1400": entry = e
	check(app.start_campaign(entry, "JASH"), "Campaign starts")
	if failures: quit(1); return
	if is_instance_valid(app.setup_window): app.setup_window.hide()
	app._pause_clock(); app._resume_after_event = false
	for i in 30:
		await process_frame
		if app.state.get("events", []).is_empty(): break
		if is_instance_valid(app.event_dialog):
			var kind: String = app.state.events[0].get("type", "")
			app._event_answer(0 if kind in ["choice", "jp_choice", "ai_diplomacy"] else -1)
	app._pause_clock()
	app._open_nation_management("Finance")
	await frames(25)
	var tabs = app._nation_panel
	check(tabs.get_tab_count() == 7, "All seven Nation Management sections retained")
	check(tabs.theme == Style.make_theme(), "Nation Management shares Finance theme")
	check(tabs.get_theme_color("font_color", "TooltipLabel") == Color.WHITE, "Shared tooltips use white text")
	var menu = app._finance_menu
	var quote: Dictionary = Native.invoke("finance", {"compact":true}).finance
	check(menu._amounts.size() == 5, "Five monthly budget amount labels")
	for kind: String in menu._amounts:
		var amount: Label = menu._amounts[kind]
		check(amount.text.contains("%.2f" % float(quote.budget_lines[kind].amount)) and amount.tooltip_text.length() > 100, "Ledger amount and detailed tooltip: " + kind)
	var slider_id: int = menu._sliders.cultural.get_instance_id()
	menu.update_totals(quote)
	check(menu._sliders.cultural.get_instance_id() == slider_id, "Ledger refresh retains slider controls")
	menu._sliders.cultural.value = 40
	menu._commit_budget("cultural", true)
	await frames()
	quote = Native.invoke("finance", {"compact":true}).finance
	check(menu._amounts.cultural.text.contains("%.2f" % float(quote.budget_lines.cultural.amount)), "Committing a slider updates its actual monthly amount")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v280_finance_gui.png")
	var dimensions: Vector2i = app._nation_dialog.size
	# Lazy pages remain accessible and use the same nested tab artwork.
	for section: String in ["Country", "Society", "Military", "Technology", "Diplomacy", "Estates"]:
		tabs.show_section(section)
		await frames(15)
		check(not tabs.bodies[section].get_children().is_empty(), "Retained page contents: " + section)
		check(app._nation_dialog.size == dimensions, "Stable window dimensions: " + section)
	var estates = tabs.bodies.Estates.get_child(0)
	check(estates.pages.get_tab_count() == 2 and estates.pages.get_tab_title(1) == "Quests", "Estates has Quests subtab")
	estates.pages.current_tab = 1
	await frames()
	check(estates.find_child("SecretObjective", true, false) != null, "Secret Objective shown with Estate quests")
	var before: Dictionary = Native.invoke("country").country
	estates._open_diet()
	await frames()
	var picker: Window = app.get_node_or_null("EstateDiet")
	check(is_instance_valid(picker) and picker.visible, "Call Diet opens quest selection")
	check(picker.size.y <= root.size.y - 40, "Diet picker fits viewport")
	var unchanged: Dictionary = Native.invoke("country").country
	check(before.get("treasury") == unchanged.get("treasury"), "Opening Diet charges nothing")
	picker.hide(); app.remove_child(picker); picker.queue_free()
	await frames()
	check(Native.invoke("estate_quests").active.is_empty(), "Cancelling creates no quest")
	estates._open_diet(); await frames()
	picker = app.get_node("EstateDiet")
	var choose: Button = picker.find_child("AcceptQuest", true, false)
	check(is_instance_valid(choose), "Current Estate offers have acceptance buttons")
	choose.pressed.emit(); await frames(25)
	var active: Dictionary = Native.invoke("estate_quests").active
	check(not active.is_empty() and not is_instance_valid(app.get_node_or_null("EstateDiet")), "Accepting starts quest and closes picker")
	check(estates.pages.current_tab == 1, "Estate refresh preserves selected Quests page")
	if active.get("type") == "privilege":
		check(Native.invoke("privilege", {"estate":str(active.estate).get_slice(":",1), "privilege":active.target}).get("ok",false), "Real privilege action fulfils quest")
		app._render_state(Native.invoke("snapshot")); estates.refresh(); await frames()
		var quests: Dictionary = Native.invoke("estate_quests")
		check(quests.active.is_empty() and not quests.history.is_empty(), "Completed request moves to history")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v280_estate_quests_gui.png")
	var hired: Dictionary = Native.invoke("hire_general")
	check(hired.get("ok",false), "General available for actual trait-card check")
	if hired.get("ok",false):
		preload("res://ui/character_card.gd").open(app, str(hired.leader.person_id))
		await frames()
		var card: Window = app.get_node("CharacterCard")
		var traits: Control = card.find_child("Traits", true, false)
		var hover_targets := 0
		for node in traits.find_children("*", "Control", true, false):
			if not node.tooltip_text.is_empty() and node.mouse_filter == Control.MOUSE_FILTER_STOP: hover_targets += 1
		check(hover_targets >= 6, "Trait labels and icons receive hover and have descriptions")
		check(card.get_theme_color("font_color", "TooltipLabel") == Color.WHITE, "Character tooltips remain white")
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png("res://reports/v280_traits_gui.png")
	print("v280 actual GUI: ", checks, " checks; ", failures, " failures")
	quit(0 if failures == 0 else 1)
