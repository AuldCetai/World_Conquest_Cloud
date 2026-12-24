extends RefCounted
## Show the same uncropped sign in the construction quote and in the completed project.
const Ink = preload("res://ui/title_style.gd")
const PopupLayout = preload("res://ui/popup_layout.gd")
const ART := "res://Assets/backgrounds/japan_trade_island.png"
const SETTLED_ART := "res://Assets/backgrounds/japan_dutch_settlement.png"
const PROJECT := "Artificial Island"
const GREEN := Color("#b7ec98")
const RED := Color("#ffaaa0")

static func art(parent: Control, width: float, height: float, settled := false) -> void:
	var scene := TextureRect.new()
	scene.name = "IslandArt"
	scene.texture = load(SETTLED_ART if settled else ART)
	scene.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	scene.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	scene.custom_minimum_size = Vector2(width,height)
	scene.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	scene.mouse_filter = Control.MOUSE_FILTER_IGNORE
	scene.accessibility_description = "A bridge leads past a guardhouse to an island with a sign reading Very Trade Island, Free to Settle, Boomstick People."
	if settled: scene.accessibility_description = "A Dutch port town fills the island. Merchant ships are unloading at the quay."
	parent.add_child(scene)

static func _line(box: Control, message: String, px: int, color: Color = Ink.IVORY, heading := false) -> Label:
	var label := Ink.label(box,message,px,color,heading)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	return label

static func quote(box: VBoxContainer, view: Dictionary, removing := false, compact := false, place := "") -> void:
	var done := int(view.level) > 1 and int(view.queued) == 0
	var width := box.custom_minimum_size.x
	var title := "Artificial Island Project" if not done else "Very Trade Island"
	if view.settled: title = "Dutch Trading Port"
	_line(box,title,21 if compact else 28,Ink.GOLD,true)
	if not place.is_empty():
		_line(box,place,16,Ink.MUTED)
	art(box,0,width * 2.0 / 3.0,view.settled)
	if not done:
		_line(box,"Recreate the natural habitat of the Dutch trader.",16)
		_line(box,"%.0f gold  ·  %d days  ·  One per coastal province" % [view.cost,view.days],16,Ink.GOLD)
	var dues := float(view.dutch_trade) + (float(view.bonus) if view.settled else 0.0)
	if done and not view.controlled: dues = 0.0
	var net := dues - float(view.upkeep)
	_line(box,"Dutch trade +%.0f  ·  Upkeep −%.0f  ·  Net %+.0f gold/month" % [dues,view.upkeep,net],16,GREEN if net>0 else RED)
	if view.settled:
		_line(box,"Founding families  ·  %d residents, including %d merchants" % [view.settlers,view.merchants],16,Ink.GOLD)
		_line(box,"Dutch Musketeers train here while the owner controls the coast.",15)
	elif done:
		_line(box,"Settlement  ·  %d / %d controlled months" % [view.months,view.wait_months],16,Ink.GOLD)
		_line(box,"Pledged  ·  %d residents, including %d merchants" % [view.settlers,view.merchants],16)
		_line(box,"On arrival  ·  Dutch Musketeers and +%d extra gold/month" % view.bonus if view.bonus else "On arrival  ·  Dutch Musketeers",15)
	else:
		_line(box,"Dutch Musketeers unlock after %d months of settlement." % view.wait_months,15)
		_line(box,"Optional trade deals attract more settlers. No harbor needed.",15,Ink.MUTED)
	if done and not view.controlled: _line(box,"Occupation suspends trade, settlement and training.",15,RED)
	if removing:
		_line(box,"End trade and recruitment here? Residents stay. No refund.",17,RED)
	elif done:
		_line(box,"Built  ·  Right-click the building to remove it." if view.removal_blocker.is_empty() else "Built  ·  "+str(view.removal_blocker),16,Ink.GOLD)
	elif int(view.queued)>0:
		_line(box,"Under construction  ·  %d days left" % view.days_left,16,Ink.GOLD)
	elif view.can_build:
		if compact: _line(box,"Click to review the project.",16,GREEN)
	else:
		_line(box,str(view.reason),16,RED)

static func review(app: Control, removing: bool) -> void:
	var generation: int = app._campaign_generation
	var province: String = app.selected_province
	while app._advancing and not app._quitting:
		await app.day_advanced
	if app._quitting or generation != app._campaign_generation or app.state.is_empty() or province != app.selected_province:
		return
	if app.has_node("IslandProject") or not app.state.events.is_empty():
		return
	var view: Dictionary = app._province_inspector.building_preview(PROJECT)
	if view.is_empty(): return
	if removing and not view.removal_blocker.is_empty():
		app._message(view.removal_blocker)
		return
	var running: bool = app._clock_running()
	app._pause_clock()
	var dialog := AcceptDialog.new()
	dialog.name = "IslandProject"
	dialog.title = "Artificial Island Project"
	dialog.borderless = true
	dialog.exclusive = true
	dialog.wrap_controls = false
	dialog.get_ok_button().hide()
	dialog.theme = Ink.make()
	dialog.theme.set_stylebox("panel","AcceptDialog",Ink.plate("#0d1d19","#ca9e55",2,14))
	app.add_child(dialog)
	var body := VBoxContainer.new()
	var available := app.get_window().get_visible_rect().size
	body.custom_minimum_size.x = minf(available.x-98,clampf((available.y-392)*1.5,340,630))
	body.add_theme_constant_override("separation",7)
	PopupLayout.attach(dialog,body)
	quote(body,view,removing,false,str(app._province_inspector._last_view.province.get("name",province)))
	var actions := HBoxContainer.new()
	actions.alignment = BoxContainer.ALIGNMENT_CENTER
	actions.add_theme_constant_override("separation",12)
	body.add_child(actions)
	var back := Button.new()
	back.name = "Cancel"
	back.text = "Cancel" if removing or view.can_build else "Close"
	back.custom_minimum_size = Vector2(108,40)
	back.pressed.connect(dialog.queue_free)
	actions.add_child(back)
	if removing or view.can_build:
		var submit := Button.new()
		submit.name = "Confirm"
		submit.text = "Remove Island" if removing else "Build Island  ·  %.0f gold" % view.cost
		submit.custom_minimum_size = Vector2(186,40)
		submit.pressed.connect(func():
			if dialog.is_queued_for_deletion(): return
			dialog.queue_free()
			if generation == app._campaign_generation:
				app._act("remove_building" if removing else "build",{"province":province,"building":PROJECT}))
		actions.add_child(submit)
	dialog.canceled.connect(dialog.queue_free)
	dialog.tree_exited.connect(func():
		if running and generation == app._campaign_generation and app.is_inside_tree() and not app.state.is_empty() and app.state.events.is_empty() and not app.state.get("game_over",false):
			app._run_clock.call_deferred(),CONNECT_ONE_SHOT)
	PopupLayout.show_body(body)
	back.grab_focus()
