extends VBoxContainer
const Art = preload("res://ui/economy_style.gd")
const Controls = preload("res://ui/imperial_controls.gd")
const Native=preload("res://ui/native_campaign.gd")
const Province=preload("res://ui/province_inspector.gd")
const RECRUIT_TYPES := ["infantry", "cavalry", "artillery", "matchlock"]
const RECRUIT_LIMIT := 5
const JapanUnitRoster = preload("res://ui/japan_unit_roster.gd")
const Training = preload("res://ui/japan_training.gd")
const Command = preload("res://ui/battle_command.gd")
var show_units := false
var _selection: Array=[]
var _view_button: Button
var app: Control
var image: TextureRect
var frame: PanelContainer
var summary: Label
var cards: VBoxContainer
var rows: Dictionary={}
static var art_catalog: Dictionary={}
var image_path: String=""
var missing_image: Label
var _replenish: Button
var _recruit_button: Button
var _recruit_panel: VBoxContainer
var _recruit_rows: Dictionary = {}
var _roster: JapanUnitRoster
var _recruit_status: Label
var _recruit_sites: Label
var _recruit_commit: Button
var _recruit_army := ""
var _recruit_generation := -1
var _recruit_draft: Dictionary = {}
var _recruit_submitting := false
var _summary_stats: Label
var _morale: ProgressBar
var _supply: ProgressBar
var _morale_text: Label
var _supply_text: Label
var _reset_draft: Button
var _queue_key: Array = []
var _orders: Array = []

func configure(host: Control) -> void:
	app=host;name="ArmyInspector";theme=preload("res://ui/campaign_style.gd").parchment_theme()
	frame=PanelContainer.new();add_child(frame)
	var border:=StyleBoxFlat.new();border.set_border_width_all(2);border.border_color=Color("#d9ad62");border.bg_color=Color("#b9a98a");frame.add_theme_stylebox_override("panel",border)
	image=TextureRect.new();image.name="ArmyImage";image.custom_minimum_size.y=Province.PREVIEW_HEIGHT;image.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;image.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED;frame.add_child(image)
	missing_image=Province.missing_art_label(image)
	_make_header()
	app._army_sidebar.resized.connect(_fit_portrait)
	_fit_portrait()
	var actions:=GridContainer.new();actions.columns=6;actions.name="ArmyActions";add_child(actions)
	_replenish=app._button(actions,"Replenish lead",func():app._act("replenish",{"army":app.selected_army}),false)
	app._army_order_buttons.append(_replenish)
	var impress: Button=app._button(actions,"",func():app._act("peasant_levy",{"province":str(app._player_army(app.selected_army).get("province","")),"impress":true}),false)
	impress.set_meta("peasant_action",true)
	impress.name="ImpressPeasants";impress.icon=app._texture("res://Assets/ui/army_actions/impress.png");impress.expand_icon=true
	impress.tooltip_text="During war, refill all own Peasant regiments here from the Area population. Five years: -10% production; affected third parties lose opinion."
	app._army_order_buttons.append(impress)
	actions.move_child(impress,1)
	app._army_order_buttons.append(app._button(actions,"Retreat lead",func():app._act("retreat",{"army":app.selected_army}),false))
	var stop: Button=app._button(actions,"Stop Movement",app._stop_selected_armies,false);stop.name="StopMovement";app._army_order_buttons.append(stop)
	app._army_order_buttons.append(app._button(actions,"Generals",app._open_generals,false))
	app._army_order_buttons.append(app._button(actions,"Army Commands",app._open_army_commands,false))
	_recruit_button = Button.new()
	actions.add_child(_recruit_button)
	_recruit_button.name = "RecruitRegiments"
	_recruit_button.text = "Recruit Regiments"
	_recruit_button.toggle_mode = true
	_recruit_button.disabled = true
	_recruit_button.toggled.connect(func(open: bool):
		_recruit_panel.visible = open
		if open: _refresh_recruitment()
		_fit_portrait())
	_recruit_panel = VBoxContainer.new()
	_recruit_panel.name = "RecruitRegimentList"
	add_child(_recruit_panel)
	_recruit_panel.hide()
	_roster = JapanUnitRoster.new()
	_recruit_panel.add_child(_roster)
	_roster.setup(app, _adjust_recruitment)
	for kind: String in RECRUIT_TYPES:
		var row := HBoxContainer.new()
		_recruit_panel.add_child(row)
		app._label(row, kind.capitalize()).size_flags_horizontal = Control.SIZE_EXPAND_FILL
		var minus: Button = app._button(row, "−", _adjust_recruitment.bind(kind, -1), false)
		minus.name = kind.capitalize() + "Minus"
		var quantity: Label = app._label(row, "0")
		quantity.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		quantity.custom_minimum_size.x = 24
		var plus: Button = app._button(row, "+", _adjust_recruitment.bind(kind, 1), false)
		plus.name = kind.capitalize() + "Plus"
		_recruit_rows[kind] = {"minus": minus, "plus": plus, "quantity": quantity}
	_recruit_commit = app._button(_recruit_panel, "Queue Reinforcements", _queue_reinforcements, false)
	_recruit_commit.name = "QueueReinforcements"
	_recruit_commit.icon=app._texture("res://Assets/ui/army_actions/recruit.png")
	_recruit_commit.expand_icon=true
	_recruit_commit.add_theme_constant_override("icon_max_width",26)
	_recruit_status = app._label(_recruit_panel)
	_recruit_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_recruit_sites = app._label(_recruit_panel)
	_recruit_sites.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_view_button=app._button(actions,"Current units",func():
		var selected: String = app.selected_army
		app._after_day(self,func():
			if selected == app.selected_army and is_visible_in_tree():
				show_units = not show_units
				show_selection(_selection)),false)
	_style_actions(actions)
	for all_here in [false,true]:
		var merge: Button=app._button(actions,"",func():app._merge_sidebar_armies(all_here),false)
		merge.name="MergeAllArmies" if all_here else "MergeSelectedArmies"
		merge.icon=app._texture("res://Assets/ui/army_actions/merge_all.png" if all_here else "res://Assets/ui/army_actions/merge.png")
		merge.tooltip_text="Merge all own armies at this location" if all_here else "Merge selected armies"
		merge.accessibility_name=merge.tooltip_text
		merge.expand_icon=true;merge.add_theme_constant_override("icon_max_width",30)
		merge.custom_minimum_size=Vector2(44,44)
		app._army_order_buttons.append(merge)
	var split: Button=app._button(actions,"",_split_half,false)
	split.name="SplitArmy";split.tooltip_text="Split half the surviving regiments into a new army. Both formations keep their wounds and morale."
	split.icon=app._texture("res://Assets/ui/army_actions/commands.png");split.expand_icon=true
	app._army_order_buttons.append(split)
	var locate: Button = app._button(actions,"",_focus_selected,false)
	locate.name="LocateArmy"
	locate.accessibility_name="Locate army"
	locate.tooltip_text="Centre the map on the lead army's province."
	locate.icon=Controls._icon("army-location",24,24,'<g stroke="url(#brass)" stroke-width="2" fill="none"><circle cx="12" cy="12" r="8"/><path d="M12 0v7m0 10v7M0 12h7m10 0h7"/><circle cx="12" cy="12" r="2" fill="url(#brass)"/></g>')
	locate.expand_icon=true
	_label_actions(actions)
	cards=VBoxContainer.new();cards.name="SelectedArmyCards";add_child(cards)
	_reset_draft=app._button(_roster.toolbar, "Clear", _clear_draft, false)
	_reset_draft.add_theme_font_size_override("font_size", 14)
	_reset_draft.tooltip_text = "Clear only this request. Units already training are unaffected."
	_reset_draft.name = "ClearDraft"
	_reset_draft.hide()

func _split_half() -> void:
	var army: Dictionary=app._player_army(app.selected_army)
	var regiments: Array=army.get("regiments",[]).filter(func(r: Dictionary):return int(r.get("men",0))>0)
	var half:=int(regiments.size()/2)
	if half<1:return
	var composition: Dictionary={}
	for i in int(half):
		var unit:=str(regiments[i].unit)
		composition[unit]=int(composition.get(unit,0))+1
	await app._act("split_army",{"army":app.selected_army,"composition":composition})

func _focus_selected() -> void:
	for army: Dictionary in _selection:
		if str(army.id)==app.selected_army:
			app.world_map.focus_province(str(army.get("province","")))
			return

func _clear_draft() -> void:
	if _recruit_submitting: return
	_recruit_draft.clear()
	_recruit_status.text = ""
	_refresh_recruitment()

func _fit_portrait() -> void:
	image.custom_minimum_size.y = Province.PREVIEW_HEIGHT

func _make_header() -> void:
	var ribbon := PanelContainer.new()
	ribbon.name = "FieldReport"
	ribbon.add_theme_stylebox_override("panel", Controls.plate("0e1e25ee","8d703a",4,1))
	image.add_child(ribbon)
	ribbon.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
	ribbon.grow_vertical = Control.GROW_DIRECTION_BEGIN
	var row := HBoxContainer.new()
	ribbon.add_child(row)
	summary=Art.label("",16,Color("#fff0cb"),true)
	summary.size_flags_horizontal=SIZE_EXPAND_FILL
	summary.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	summary.mouse_filter=MOUSE_FILTER_PASS
	row.add_child(summary)
	_summary_stats = Art.label("",15,Color("#ffda83"),true)
	row.add_child(_summary_stats)
	var gauges:=HBoxContainer.new()
	add_child(gauges)
	gauges.add_theme_constant_override("separation",10)
	_morale_text=Art.label("",14,Color("#302617"))
	_supply_text=Art.label("",14,Color("#302617"))
	_morale=_gauge(gauges,_morale_text,"56773e")
	_supply=_gauge(gauges,_supply_text,"346d75")

func _gauge(row: HBoxContainer, label: Label, tint: String) -> ProgressBar:
	label.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
	label.mouse_filter=MOUSE_FILTER_PASS
	row.add_child(label)
	var bar:=ProgressBar.new()
	bar.show_percentage=false
	bar.custom_minimum_size=Vector2(45,10)
	bar.size_flags_horizontal=SIZE_EXPAND_FILL
	bar.size_flags_vertical=SIZE_SHRINK_CENTER
	bar.add_theme_stylebox_override("background",Controls.plate("c7b995","a18b61",0,3))
	bar.add_theme_stylebox_override("fill",Controls.plate(tint,"524d2f",0,3))
	bar.step=0.1
	row.add_child(bar)
	return bar

func _show_header(selection: Array, first: Dictionary) -> void:
	var men:=0
	var weighted:=0.0
	var known:=true
	var names:=PackedStringArray()
	for army: Dictionary in selection:
		names.append(str(army.get("name","Army")))
		known = known and (army.get("owner")==app.state.player_tag or army.get("known_strength",false))
		var strength:=int(army.get("men",0))
		men+=strength
		weighted+=strength*float(army.get("morale",0.))
	var single:=selection.size()==1
	summary.text=names[0] if single else "%d armies selected" % selection.size()
	summary.tooltip_text="\n".join(names)
	_summary_stats.text=Province._number(men)+" men" if known else "Strength unknown"
	var morale:=weighted*100./maxi(men,1) if known else 0.
	_morale.value=morale
	_morale_text.text="Morale  %.0f%%" % morale if known else "Morale  —"
	_morale.tooltip_text="Average morale weighted by troop strength." if known else "Morale is not known."
	_morale_text.tooltip_text=_morale.tooltip_text
	var supply: Dictionary=first.get("supply_line",{}) if known else {}
	var efficiency:=float(supply.get("efficiency",0.))*100 if supply.get("connected",false) else 0.
	_supply.value=efficiency
	_supply_text.text=("Supply" if single else "Lead supply")+("  %.0f%%"%efficiency if not supply.is_empty() else "  —")
	_supply.tooltip_text="Supply for "+str(first.get("name","the lead army"))+" from its capital. Better roads increase delivery." if not supply.is_empty() else "Supply is not known."
	if str(first.get("owner",""))==str(app.state.player_tag):
		var equipment: Dictionary=app.state.countries.get(str(app.state.player_tag),{}).get("army_supplies",{})
		_supply.tooltip_text+="\nEquipment coverage %.1f%%; equipment effectiveness %.1f%%. Quality mix is allocated proportionally from national stocks."%[100*float(equipment.get("coverage",1)),100*float(equipment.get("effectiveness",1))]
	_supply_text.tooltip_text=_supply.tooltip_text

func _label_actions(actions: GridContainer) -> void:
	var labels:=["Refill","Impress","Retreat","Stop","Leaders","Orders","Recruit","Units","Merge","All here","Split","Locate"]
	var hints:=["","Impress local peasants equally across the Area. Stationary armies only.","Retreat the lead army from the current battle.", "Stop movement for the selected armies.", "Manage your generals.", "Change formation, detach troops or assign a commander."]
	for i in actions.get_child_count():
		var action: Button=actions.get_child(i)
		action.size_flags_horizontal=SIZE_EXPAND_FILL
		action.custom_minimum_size=Vector2(53,50)
		action.icon_alignment=HORIZONTAL_ALIGNMENT_CENTER
		action.vertical_icon_alignment=VERTICAL_ALIGNMENT_TOP
		action.add_theme_constant_override("icon_max_width",24)
		if i<hints.size() and not hints[i].is_empty(): action.tooltip_text=hints[i]
		var caption:=Art.label(labels[i],12,Color("#fff2cf"))
		caption.name="Caption"
		caption.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
		caption.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
		action.add_child(caption)
		caption.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_WIDE)
		caption.offset_top=-21
		caption.offset_bottom=-5
		if action.toggle_mode:
			action.toggled.connect(func(pressed: bool):
				caption.add_theme_color_override("font_color",Color("#271b0e") if pressed else Color("#fff2cf"))
				caption.add_theme_color_override("font_shadow_color",Color.TRANSPARENT if pressed else Color("#000000bf")))


func _adjust_recruitment(kind: String, delta: int) -> void:
	_recruit_draft[kind] = clampi(int(_recruit_draft.get(kind, 0)) + delta, 0, RECRUIT_LIMIT)
	_refresh_recruitment()


static func _quantity(count: int, noun: String) -> String:
	return "%d %s" % [count, noun if count == 1 else noun + "s"]

func _refresh_recruitment() -> void:
	var total := 0
	for quantity: int in _recruit_draft.values():
		total += quantity
	var military: Dictionary = app.state.get("military", {})
	var queue_slots := int(military.get("recruitment_queue_slots", RECRUIT_LIMIT))
	var army_slots := int(military.get("recruitment_army_slots", RECRUIT_LIMIT))
	var available := mini(queue_slots, army_slots)
	var training: Dictionary = military.get("recruitment_training", {})
	var assignments := PackedStringArray()
	var japanese := military.has("unit_roster")
	var current := [military.get("recruitment_queue", []), training, military.get("recruitment_prices",{}), military.get("unit_roster",[])]
	if current != _queue_key:
		_queue_key = current
		_orders = Training.orders(military) if japanese else military.get("recruitment_queue", [])
	var orders := _orders
	if japanese: _roster.show_training(orders,_recruit_army)
	for order: Dictionary in orders:
		if order.get("reinforce_army") == _recruit_army:
			var site := str(order.get("province", ""))
			var province: Dictionary = app.map_catalog.get("provinces", {}).get(site, {})
			if japanese:
				var status := "Queued" if order.waiting else "Paused" if order.eta == 0 else "%dd left" % order.eta
				var line := "%s  ·  %s  ·  %s\n%d/%d training days  ·  Supply %.0f%%" % [
					province.get("name", site), order.name, status, order.training_days, order.days, order.supply * 100]
				if not order.reason.is_empty(): line += "\n" + order.reason
				assignments.append(line)
				continue
			var progress: Dictionary = training.get(site, {})
			var line := "%s · %s · %d/%s" % [str(order.unit).capitalize(),
				province.get("name", site), order.get("training_days", 0), _quantity(progress.get("days", 0), "day")]
			if progress.has("supply"):
				line += " · Capital supply %.0f%%" % (100.0*progress.supply)
			var reason := str(progress.get("reason", ""))
			if not reason.is_empty():
				line += "\n" + reason
			assignments.append(line)
	var limit_hint := "National queue slots remaining: %d." % queue_slots
	if army_slots < queue_slots:
		limit_hint = "Room for %s. Build Armories for more capacity." % _quantity(army_slots, "more regiment")
	_roster.visible = not (military.get("unit_roster", []) as Array).is_empty()
	# Keep the queue action above the scroll fold when browsing seven types.
	var toolbar: Control = _roster.toolbar if _roster.visible else _recruit_panel
	if _recruit_commit.get_parent() != toolbar:
		_recruit_commit.reparent(toolbar)
		if _roster.visible:
			_recruit_commit.add_theme_font_size_override("font_size", 15)
			_recruit_commit.size_flags_horizontal = SIZE_EXPAND_FILL
		else:
			_recruit_commit.remove_theme_font_size_override("font_size")
			_recruit_panel.move_child(_recruit_commit, _recruit_status.get_index())
	var locked := false
	var cost := 0.0
	for kind: String in RECRUIT_TYPES:
		var row: Dictionary = _recruit_rows[kind]
		row.plus.get_parent().visible = not _roster.visible
		if _roster.visible: continue
		var quantity := int(_recruit_draft.get(kind, 0))
		row.quantity.text = str(quantity)
		row.minus.disabled = _recruit_submitting or quantity == 0
		row.plus.disabled = _recruit_submitting or total >= available
		row.minus.tooltip_text = "No %s selected to remove." % kind if quantity == 0 else "Request one fewer regiment."
		row.plus.tooltip_text = limit_hint if total >= available else "Request one more regiment."
		var quote: Dictionary = military.get("recruitment_prices",{}).get(kind,{})
		if not quote.is_empty():
			row.plus.tooltip_text += "\n%.2f gold on completion · %s before supply effects" % [quote.gold, _quantity(quote.days, "day")]
		if kind=="matchlock":
			row.plus.get_parent().visible = military.has("matchlocks_unlocked")
			if not military.get("matchlocks_unlocked",false):
				row.plus.disabled = true
				row.plus.tooltip_text = "Research Matchlock Adoption first."
	_recruit_commit.text = "Queue Reinforcements"
	_recruit_commit.tooltip_text = "Choose at least one regiment. " + limit_hint if total == 0 else limit_hint
	if _roster.visible:
		for unit: Dictionary in military.unit_roster:
			var count := int(_recruit_draft.get(unit.id, 0))
			if count == 0: continue
			cost += count * float(JapanUnitRoster.quoted(unit, military).gold)
			var site := JapanUnitRoster.local_reason(unit, true, {}, "", count)
			if not unit.available or not site.is_empty():
				locked = true
				_recruit_commit.tooltip_text = unit.reason if not unit.available else site
		if army_slots < queue_slots:
			limit_hint = "Open slots %d. Expand military buildings for more." % army_slots
			if not locked: _recruit_commit.tooltip_text = limit_hint
		var reason := "All open slots selected." if total > 0 and total == available else limit_hint
		_roster.refresh(military, reason if total >= available else "", _recruit_draft, _recruit_submitting)
		_roster._block.hide() # Capacity feedback belongs to the disabled controls.
		if total > 0:
			_recruit_commit.text = "Queue %d  ·  %.2f g  ·  %d men" % [total, cost, total * 200]
			_recruit_commit.tooltip_text += "\nNearest free provinces train the requested units. Payment uses the price at completion."
		_recruit_status.visible = not _recruit_status.text.is_empty()
	else:
		_recruit_status.show()
	_reset_draft.visible = _roster.visible and total > 0
	_reset_draft.disabled = _recruit_submitting
	_recruit_commit.disabled = _recruit_submitting or total == 0 or total > available or locked
	_recruit_sites.text = "\n".join(assignments)
	_recruit_sites.tooltip_text = "Time until training finishes at current supply. March time to the receiving army is separate." if japanese else ""
	_recruit_sites.visible = not assignments.is_empty()


func _queue_reinforcements() -> void:
	if _recruit_submitting or _recruit_army.is_empty():
		return
	var army := _recruit_army
	var generation := _recruit_generation
	var quantities := _recruit_draft.duplicate()
	_recruit_submitting = true
	_refresh_recruitment()
	await app._after_day(self, func():
		if generation != app._campaign_generation or army != app.selected_army:
			return
		var response := Native.invoke("recruit_for_army", {"army": army, "quantities": quantities})
		_recruit_status.text = response.get("message", "Could not queue reinforcements.")
		app._message(_recruit_status.text)
		if response.get("ok", false):
			_recruit_draft.clear()
			app._render_state(Native.invoke("snapshot")))
	_recruit_submitting = false
	_refresh_recruitment()


static func expected_art(year: int,region: String) -> String:
	var period: String="early" if year<1480 else "middle" if year<=1560 else "late"
	var token: String=region.strip_edges().to_lower().replace(" ","_").replace("-","_")
	return period+"_"+token+"_army.png"

static func art_path(year: int,region: String) -> String:
	if art_catalog.is_empty():
		for file: String in DirAccess.get_files_at("res://Assets/ui/armies"):
			if file.get_extension().to_lower()=="png":art_catalog[file.to_lower()]="res://Assets/ui/armies/"+file
	return str(art_catalog.get(expected_art(year,region),""))

func _clear_selection() -> void:
	# A disappearing foreign army may be followed by a different visibility
	# snapshot before the next selection. Do not retain its portrait or rows.
	hide()
	for entry: Dictionary in rows.values():
		cards.remove_child(entry.panel)
		entry.panel.queue_free()
	rows.clear()
	show_units=false
	summary.text=""
	summary.tooltip_text=""
	_summary_stats.text=""
	_morale.value=0.
	_supply.value=0.
	_morale_text.text=""
	_supply_text.text=""
	image.texture=null
	image_path=""
	image.tooltip_text=""
	_recruit_draft.clear()
	_recruit_army=""
	_recruit_generation=-1
	_recruit_status.text=""
	_recruit_sites.text=""
	_recruit_button.set_pressed_no_signal(false)
	_recruit_panel.hide()
	_queue_key=[]
	_orders=[]
	_roster.show_training([])

func show_selection(selected: Array) -> void:
	_selection=selected
	if selected.is_empty():
		_clear_selection()
		return
	show()
	_view_button.get_node("Caption").text="Details" if show_units else "Units"
	_view_button.accessibility_name="Army details" if show_units else "Current units"
	_view_button.tooltip_text=_view_button.accessibility_name
	var active: Dictionary={}
	var first: Dictionary=selected[0]
	var lead: Dictionary = {}
	for army: Dictionary in selected:
		if str(army.id)==app.selected_army and army.get("owner")==app.state.player_tag:
			lead=army
			break
	if not lead.is_empty(): first=lead
	var lead_id := str(lead.get("id", ""))
	var generation: int = app._campaign_generation
	if lead_id != _recruit_army or generation != _recruit_generation:
		_recruit_army = lead_id
		_recruit_generation = generation
		_recruit_draft.clear()
		_recruit_status.text = ""
		_recruit_button.set_pressed_no_signal(false)
		_recruit_button.get_node("Caption").add_theme_color_override("font_color",Color("#fff2cf"))
		_recruit_button.get_node("Caption").add_theme_color_override("font_shadow_color",Color("#000000bf"))
		_recruit_panel.hide()
		_fit_portrait()
		_queue_key.clear()
	_show_header(selected,first)
	_recruit_button.disabled = lead_id.is_empty() or lead.has("reinforce_army")
	if lead_id.is_empty():
		_recruit_button.tooltip_text = "Select one of your armies to recruit."
	elif lead.has("reinforce_army"):
		_recruit_button.tooltip_text = "This detachment is delivering reinforcements. Select its receiving army to recruit more."
	else:
		_recruit_button.tooltip_text = "Recruit for " + str(lead.get("name", "the selected army"))
	if _recruit_panel.visible:
		_refresh_recruitment()
	var tag: String=str(first.get("owner",""));var capital: String=str(app.state.countries.get(tag,{}).get("capital",""))
	var region: String=str(app.world_map.data.provinces.get(capital,{}).get("region",""))

	frame.show()
	var art_culture: String = str(app.state.countries.get(tag, {}).get("primary_culture", app.map_catalog.countries.get(tag, {}).get("primary_culture", "")))
	var art_key := expected_art(int(app.state.date.year), region) + ":" + art_culture
	if art_key != image_path:
		image_path = art_key
		var path:=art_path(int(app.state.date.year),region)
		image.texture = Province._asset(path) if not path.is_empty() else preload("res://ui/army_art.gd").painting(int(app.state.date.year), region, art_culture)
	missing_image.visible=image.texture==null
	missing_image.text="Missing texture\n"+expected_art(int(app.state.date.year),region)
	missing_image.tooltip_text="res://Assets/ui/armies/"+expected_art(int(app.state.date.year),region)
	image.tooltip_text="Army of "+tag+" | Capital region: "+region
	frame.get_theme_stylebox("panel").border_color=Color("#d9ad62") if app.dark_theme else Color("#78634c")
	refresh_actions()
	_replenish.text=""
	_replenish.tooltip_text="Choose one of your armies to request replacements."
	_replenish.get_node("Caption").text="Refill"
	# Multiple selected formations often belong to one clan. Keep the
	# lookup local to this refresh so deaths and promotions show immediately.
	var people_by_owner := {}
	for army: Dictionary in selected:
		var id: String=str(army.id);active[id]=true
		if not rows.has(id):
			var panel:=PanelContainer.new();cards.add_child(panel)
			var outline:=StyleBoxFlat.new();outline.bg_color=Color("#e5ddcd");outline.border_color=Color("#b69c70");outline.set_border_width_all(1);outline.content_margin_left=8;outline.content_margin_right=8;outline.content_margin_top=6;outline.content_margin_bottom=6;panel.add_theme_stylebox_override("panel",outline)
			var content := VBoxContainer.new()
			panel.add_child(content)
			var label:=Label.new()
			label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			label.add_theme_font_size_override("font_size",15)
			content.add_child(label)
			var general_label:=Label.new()
			general_label.name="General"
			general_label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
			content.add_child(general_label)
			content.move_child(general_label,0)
			general_label.add_theme_font_size_override("font_size",16)
			rows[id]={"panel":panel,"label":label,"content":content,"general":general_label}
		if army.get("owner")==app.state.player_tag:
			var origins_signature: Array=[]
			for regiment: Dictionary in army.get("regiments",[]):
				var company:=str(regiment.get("ronin_company",""))
				if not company.is_empty() and not company in origins_signature:origins_signature.append(company)
			origins_signature.sort()
			if rows[id].get("origins_signature",null)!=origins_signature:
				if rows[id].has("origins"):
					rows[id].content.remove_child(rows[id].origins)
					rows[id].origins.queue_free()
					rows[id].erase("origins")
				rows[id].origins_signature=origins_signature
				if not origins_signature.is_empty():
					var origins:=preload("res://ui/ronin_origins.gd").new()
					rows[id].content.add_child(origins)
					origins.configure(app,id)
					rows[id].origins=origins

		rows[id].general.set_meta("character_id","")
		rows[id].general.tooltip_text=""
		var known: bool=bool(army.get("known_strength",false)) or army.get("owner")==app.state.player_tag
		var career: Dictionary = army.get("jp_command", {}) if known else {}
		if rows[id].has("command"):
			Command.refresh(rows[id].command, career)
		elif not career.is_empty():
			rows[id].command = Command.add_card(rows[id].content, career)
			rows[id].content.move_child(rows[id].command, 0)
		var place_id := str(army.get("province",""))
		var place := str(app.map_catalog.provinces.get(place_id,{}).get("name",place_id))
		var status := str(army.get("status","")).capitalize()
		var lines := PackedStringArray()
		if selected.size()>1: lines.append(str(army.get("name",id))+" · "+str(army.owner))
		if army.get("owner")!=app.state.player_tag:
			var country: Dictionary = app.state.countries.get(army.get("owner",""),{})
			lines.append(str(country.get("short_name",country.get("name",army.get("owner","")))))
		lines.append(status + "  ·  " + place + ("  ·  %s formation" % str(army.get("formation","line")).capitalize() if known else ""))
		if known and army.has("supply_line"):
			var supply: Dictionary=army.supply_line
			var home := str(supply.get("capital",""))
			var capital_name := str(app.map_catalog.provinces.get(home,{}).get("name",home))
			var label := "Supply from %s" % capital_name if not home.is_empty() else "Supply"
			if not supply.connected: lines.append(label+" cut off · no replacements")
			elif supply.links == 0: lines.append("Local supply  ·  "+capital_name+" (capital)")
			else:
				lines.append("%s · %s · %s" % [label, _quantity(supply.links, "link"),
					_quantity(supply.improved, "upgraded province")])
			var requested := bool(army.get("request_replacements",false))
			# Native japan_rest grants morale daily but settles refills on the
			# first day of a month using thirty days of accumulated supply.
			lines.append("At rest  ·  Morale +%.2f points/day" % (100.*supply.morale_gain))
			if supply.connected:
				lines.append("Refills  ·  Up to %s men/month per Peasant regiment" % String.num(minf(200.,30.*float(supply.replacement_rate)),1).trim_suffix(".0"))
			if requested:
				var country: Dictionary=app.state.countries.get(army.owner,{})
				var wait := "Awaiting monthly replacement delivery"
				if not army.get("replacement_home",false): wait="Replacements paused · own core province required"
				elif not supply.connected: wait="Replacements paused · supply cut off"
				elif army.status not in ["stationed","visiting"]: wait="Replacements paused · army must rest"
				elif country.get("manpower",0)<=0: wait="Replacements paused · no manpower"
				elif country.get("treasury",0)<=0: wait="Replacements paused · no gold"
				lines.append(wait)
			if id == app.selected_army:
				_replenish.get_node("Caption").text="Cancel" if requested else "Refill"
				_replenish.accessibility_name="Stop refills" if requested else "Replenish lead"
				_replenish.tooltip_text="Stop requesting replacements." if requested else "Refill surviving Peasant regiments monthly while at rest on owned core land. Each replacement costs one manpower and 0.01 gold before inflation. Better roads from the capital speed up delivery."
		var travel: Dictionary = army.get("travel", {})
		if not travel.is_empty():
			var provinces: Dictionary = app.world_map.data.provinces
			var destination := str(travel.destination)
			var destination_name := str(provinces.get(destination, {}).get("name", destination))
			lines.append("Moving to: " + destination_name)
			if travel.days_remaining != null:
				var eta_label := "Estimated arrival" if travel.eta_estimated else "Arrival"
				lines.append("%s in %s" % [eta_label, _quantity(travel.days_remaining, "day")])
			if travel.target != destination:
				var next_name := str(provinces.get(travel.target, {}).get("name", travel.target))
				if travel.leg_days_remaining != null:
					next_name += " (in %s)" % _quantity(travel.leg_days_remaining, "day")
				lines.append("Next province: " + next_name)
			var contact := str(travel.get("expected_battle_target", ""))
			if not contact.is_empty():
				var encounter := str(provinces.get(contact, {}).get("name", contact))
				if travel.get("expected_battle_days_remaining") != null:
					encounter += " in %s" % _quantity(travel.expected_battle_days_remaining, "day")
				lines.append("Battle expected at " + encounter)
		if known:
			if selected.size()>1: lines.append("%s men  ·  Morale %.0f%%" % [Province._number(army.get("men",0)),100*float(army.get("morale",0))])
			if army.has("reinforce_army"):
				var recipient: Dictionary = app._player_army(str(army.reinforce_army))
				lines.append("Reinforcing " + str(recipient.get("name", army.reinforce_army)))
				if army.get("status") in ["stationed", "visiting"]:
					lines.append("Waiting for a safe route or for the receiving army to halt.")
			var leader: String=str(army.get("general_id",""));var general: String="None"
			if not leader.is_empty() and not show_units:
				general=leader
				if not people_by_owner.has(army.owner):
					people_by_owner[army.owner] = Native.invoke("persons",{"country":army.owner}).get("persons",{}).values()
				for person: Dictionary in people_by_owner[army.owner]:
					if person.get("leader_id")==leader:
						general=str(person.name)+" (age %d)" % person.age
						rows[id].general.tooltip_text="Right-click for character details."
						preload("res://ui/character_card.gd").bind_person(rows[id].general,app,str(person.id))
						break
			rows[id].general.text="General  ·  "+general
		else:
			lines.append("Troops, composition and general · Unknown")
		rows[id].label.text="\n".join(lines)
		rows[id].label.visible=not (show_units and known)
		if show_units and known:
			_units(rows[id],army,selected.size()>1)
		elif rows[id].has("table"):
			rows[id].table.hide()
		if not known: rows[id].general.text="General: Unknown"
		rows[id].general.visible=known and not show_units
	for id: String in rows.keys():
		if not active.has(id):rows[id].panel.queue_free();rows.erase(id)

func _units(card: Dictionary, army: Dictionary, group: bool) -> void:
	if not card.has("table"):
		var table:=GridContainer.new()
		table.name="RegimentTable"
		table.columns=4
		table.add_theme_constant_override("h_separation",9)
		table.add_theme_constant_override("v_separation",1)
		card.content.add_child(table)
		card.table=table
		for heading: String in ["Regiment","Men","Morale","Fortitude"]:
			var title:=Art.label(heading,14,Color("#66502d"),true)
			title.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
			if heading=="Regiment":
				title.size_flags_horizontal=SIZE_EXPAND_FILL
				title.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
			else:
				title.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
			table.add_child(title)
	var table: GridContainer = card.table
	table.show()
	var table_key: Array=[army.get("regiments",[]),app.state.military.get("unit_roster",[]),group,army.get("name","")]
	if card.get("table_key",[])==table_key: return
	card.table_key=table_key
	table.get_child(0).text=str(army.get("name","Regiment")) if group else "Regiment"
	var index:=4
	for regiment: Dictionary in army.get("regiments",[]):
		var display := JapanUnitRoster.display_name(app.state.military, regiment.unit)
		var peasant := bool(regiment.get("peasant",str(regiment.unit) in ["infantry","militia"]))
		var morale:=float(regiment.get("morale",1))
		var fortitude:=float(regiment.get("fortitude",1))
		var values: Array=[display,str(int(regiment.men)),"%.0f%%"%(morale*100),"%.0f%%"%(fortitude*100)]
		for column in 4:
			if index>=table.get_child_count():
				var cell:=Art.label("",14,Color("#352a1e"))
				cell.mouse_filter=MOUSE_FILTER_PASS
				cell.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
				if column==0:
					cell.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
					cell.size_flags_horizontal=SIZE_EXPAND_FILL
				else: cell.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
				table.add_child(cell)
			var label: Label=table.get_child(index)
			label.show()
			label.text=values[column]
			label.tooltip_text=display+(" · Peasant regiment" if peasant else "")+"\n%d men · Morale %.1f%% · Fortitude %.1f%%"%[regiment.men,morale*100,fortitude*100]
			if column>=2:
				label.add_theme_color_override("font_color",Color("#873326") if (morale if column==2 else fortitude)<0.5 else Color("#375126"))
			index+=1
	for extra in range(index,table.get_child_count()): table.get_child(extra).hide()

func _style_actions(actions: Control) -> void:
	var keys := ["replenish", "retreat", "stop", "general", "commands", "recruit", "units"]
	var index := 0
	for button: Button in actions.get_children():
		if button.has_meta("peasant_action"):continue
		var key: String=keys[mini(index,keys.size()-1)]
		button.icon=app._texture("res://Assets/ui/army_actions/"+key+".png")
		button.expand_icon=true;button.add_theme_constant_override("icon_max_width",30)
		button.accessibility_name=button.text
		button.tooltip_text=button.text
		button.text=""
		button.custom_minimum_size=Vector2(44,44)
		index+=1

func refresh_actions() -> void:
	if not is_instance_valid(app) or app.state.is_empty():return
	var levy:=Native.invoke("levy_options",{"province":str(app._player_army(app.selected_army).get("province",""))})
	var impress_button: Button=get_node("ArmyActions/ImpressPeasants")
	impress_button.disabled=not levy.get("details",{}).get("ok",false)
	impress_button.tooltip_text="Impress peasants equally from the current Area into all stationary own Peasant regiments here. Five years: -10% production; third parties lose opinion.\n"+str(levy.get("impress",""))
	var split_button: Button=get_node("ArmyActions/SplitArmy")
	var split_lead: Dictionary=app._player_army(app.selected_army)
	split_button.disabled=split_lead.get("status","")!="stationed" or split_lead.get("regiments",[]).filter(func(r: Dictionary):return int(r.get("men",0))>0).size()<2
