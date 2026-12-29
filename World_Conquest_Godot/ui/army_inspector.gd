extends VBoxContainer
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

func configure(host: Control) -> void:
	app=host;name="ArmyInspector";theme=preload("res://ui/campaign_style.gd").parchment_theme()
	frame=PanelContainer.new();add_child(frame)
	var border:=StyleBoxFlat.new();border.set_border_width_all(2);border.border_color=Color("#d9ad62");border.bg_color=Color("#b9a98a");frame.add_theme_stylebox_override("panel",border)
	image=TextureRect.new();image.name="ArmyImage";image.custom_minimum_size.y=Province.PREVIEW_HEIGHT;image.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;image.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED;frame.add_child(image)
	missing_image=Province.missing_art_label(image)
	summary=app._label(self);summary.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	var actions:=GridContainer.new();actions.columns=6;actions.name="ArmyActions";add_child(actions)
	_replenish=app._button(actions,"Replenish lead",func():app._act("replenish",{"army":app.selected_army}),false)
	app._army_order_buttons.append(_replenish)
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
		frame.show())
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
	_recruit_commit.icon=preload("res://ui/army_action_art.gd").painting("queue")
	_recruit_commit.expand_icon=true
	_recruit_commit.add_theme_constant_override("icon_max_width",26)
	_recruit_status = app._label(_recruit_panel)
	_recruit_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_recruit_sites = app._label(_recruit_panel)
	_recruit_sites.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var peasants:=preload("res://ui/peasant_service.gd").new();add_child(peasants);peasants.configure(app,actions)
	_view_button=app._button(actions,"Current units",func():show_units=not show_units;show_selection(_selection),false)
	_style_actions(actions)
	for all_here in [false,true]:
		var merge: Button=app._button(actions,"",func():app._merge_sidebar_armies(all_here),false)
		merge.name="MergeAllArmies" if all_here else "MergeSelectedArmies"
		preload("res://ui/army_action_art.gd").apply(merge,"merge_all" if all_here else "merge")
		merge.tooltip_text="Merge all own armies at this location" if all_here else "Merge selected armies"
		merge.accessibility_name=merge.tooltip_text
		merge.expand_icon=true;merge.add_theme_constant_override("icon_max_width",36)
		merge.custom_minimum_size=Vector2(44,44)
		app._army_order_buttons.append(merge)
	cards=VBoxContainer.new();cards.name="SelectedArmyCards";add_child(cards)


func _adjust_recruitment(kind: String, delta: int) -> void:
	_recruit_draft[kind] = clampi(int(_recruit_draft.get(kind, 0)) + delta, 0, RECRUIT_LIMIT)
	_refresh_recruitment()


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
	var orders: Array = Training.orders(military) if japanese else military.get("recruitment_queue", [])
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
			var line := "%s · %s · %d/%d days" % [str(order.unit).capitalize(),
				province.get("name", site), order.get("training_days", 0), progress.get("days", 0)]
			if progress.has("supply"):
				line += " · Capital supply %.0f%%" % (100.0*progress.supply)
			var reason := str(progress.get("reason", ""))
			if not reason.is_empty():
				line += "\n" + reason
			assignments.append(line)
	var limit_hint := "National queue slots remaining: %d." % queue_slots
	if army_slots < queue_slots:
		limit_hint = "Army capacity for %d more regiment(s). Build Armories for more capacity." % army_slots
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
			row.plus.tooltip_text += "\n%.2f gold on completion · %d days before supply effects" % [quote.gold,quote.days]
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
		if total > 0:
			_recruit_commit.text = "Queue %d  ·  %.2f g  ·  %d men" % [total, cost, total * 200]
			_recruit_commit.tooltip_text += "\nNearest free provinces train the requested units. Payment uses the price at completion."
		_recruit_status.visible = not _recruit_status.text.is_empty()
	else:
		_recruit_status.show()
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

func show_selection(selected: Array) -> void:
	_selection=selected
	_view_button.accessibility_name="Army details" if show_units else "Current units"
	_view_button.tooltip_text=_view_button.accessibility_name
	_view_button.icon=preload("res://ui/army_action_art.gd").painting("details" if show_units else "units")
	var active: Dictionary={}
	if selected.is_empty():return
	var first: Dictionary=selected[0]
	var lead: Dictionary = app._player_army(app.selected_army)
	var lead_id := str(lead.get("id", ""))
	var generation: int = app._campaign_generation
	if lead_id != _recruit_army or generation != _recruit_generation:
		_recruit_army = lead_id
		_recruit_generation = generation
		_recruit_draft.clear()
		_recruit_status.text = ""
		_recruit_button.set_pressed_no_signal(false)
		_recruit_panel.hide()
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
	var path:=art_path(int(app.state.date.year),region)
	var japanese: bool = app.state.military.has("unit_roster")
	frame.show()
	var art_culture: String = str(app.state.countries.get(tag, {}).get("primary_culture", app.map_catalog.countries.get(tag, {}).get("primary_culture", "")))
	var art_key := expected_art(int(app.state.date.year), region) + ":" + art_culture
	if art_key != image_path:
		image_path = art_key
		image.texture = Province._asset(path) if not path.is_empty() else preload("res://ui/army_art.gd").painting(int(app.state.date.year), region, art_culture)
	missing_image.visible=image.texture==null
	missing_image.text="Missing texture\n"+expected_art(int(app.state.date.year),region)
	missing_image.tooltip_text="res://Assets/ui/armies/"+expected_art(int(app.state.date.year),region)
	image.tooltip_text="Army of "+tag+" | Capital region: "+region
	frame.get_theme_stylebox("panel").border_color=Color("#d9ad62") if app.dark_theme else Color("#78634c")
	_replenish.text=""
	_replenish.tooltip_text=""
	summary.text="%d selected %s" % [selected.size(),"army" if selected.size()==1 else "armies"]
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
			var label:=Label.new();label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;content.add_child(label)
			var general_label:=Label.new();general_label.name="General";general_label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;content.add_child(general_label);content.move_child(general_label,0)
			rows[id]={"panel":panel,"label":label,"content":content,"general":general_label}
		if army.get("owner")==app.state.player_tag:
			var origins_signature: Array=[]
			for regiment: Dictionary in army.get("regiments",[]):
				var company:=str(regiment.get("ronin_company",""))
				if not company.is_empty() and not company in origins_signature:origins_signature.append(company)
			origins_signature.sort()
			if rows[id].get("origins_signature",null)!=origins_signature:
				if rows[id].has("origins"):rows[id].content.remove_child(rows[id].origins);rows[id].origins.queue_free()
				var origins:=preload("res://ui/ronin_origins.gd").new();rows[id].content.add_child(origins);origins.configure(app,id);rows[id].origins=origins;rows[id].origins_signature=origins_signature

		var unit_lines:=PackedStringArray()
		var known: bool=bool(army.get("known_strength",false)) or army.get("owner")==app.state.player_tag
		var career: Dictionary = army.get("jp_command", {}) if known else {}
		if rows[id].has("command"):
			Command.refresh(rows[id].command, career)
		elif not career.is_empty():
			rows[id].command = Command.add_card(rows[id].content, career)
			rows[id].content.move_child(rows[id].command, 0)
		var lines: PackedStringArray=[str(army.get("name",id))+" - "+str(army.owner),"Status: "+str(army.get("status",""))]
		if army.has("supply_line"):
			var supply: Dictionary=army.supply_line
			var home := str(supply.get("capital",""))
			var capital_name := str(app.map_catalog.provinces.get(home,{}).get("name",home))
			var label := "Supply from %s" % capital_name if not home.is_empty() else "Supply"
			lines.append("%s · %.0f%% · %d links · %d upgraded provinces" % [label,100.*supply.efficiency,supply.links,supply.improved] if supply.connected else label+" cut off · no replacements")
			var requested := bool(army.get("request_replacements",false))
			lines.append("At rest  +%.2f morale points/day · %.2f men/day per depleted regiment" % [100.*supply.morale_gain,minf(200.,30.*float(supply.replacement_rate))])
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
				lines.append("%s in %d days" % [eta_label, travel.days_remaining])
			if travel.target != destination:
				var next_name := str(provinces.get(travel.target, {}).get("name", travel.target))
				if travel.leg_days_remaining != null:
					next_name += " (in %d days)" % travel.leg_days_remaining
				lines.append("Next province: " + next_name)
			var contact := str(travel.get("expected_battle_target", ""))
			if not contact.is_empty():
				var encounter := str(provinces.get(contact, {}).get("name", contact))
				if travel.get("expected_battle_days_remaining") != null:
					encounter += " in %d days" % travel.expected_battle_days_remaining
				lines.append("Battle expected at " + encounter)
		if known:
			lines.append("%d men | Formation: %s" % [army.get("men",0),army.get("formation","line")])
			if army.has("reinforce_army"):
				var recipient: Dictionary = app._player_army(str(army.reinforce_army))
				lines.append("Reinforcing " + str(recipient.get("name", army.reinforce_army)))
				if army.get("status") in ["stationed", "visiting"]:
					lines.append("Waiting for a safe route or for the receiving army to halt.")
			var leader: String=str(army.get("general_id",""));var general: String="None"
			if not leader.is_empty():
				general=leader
				if not people_by_owner.has(army.owner):
					people_by_owner[army.owner] = Native.invoke("persons",{"country":army.owner}).get("persons",{}).values()
				for person: Dictionary in people_by_owner[army.owner]:
					if person.get("leader_id")==leader:
						general=str(person.name)+" (age %d)" % person.age
						preload("res://ui/character_card.gd").bind_person(rows[id].general,app,str(person.id))
						break
			rows[id].general.text="General: "+general
			for regiment: Dictionary in army.get("regiments", []):
				var display := JapanUnitRoster.display_name(app.state.military, regiment.unit)
				if regiment.get("peasant",str(regiment.unit) in ["infantry","militia"]):display+=" [Peasant]"
				unit_lines.append("%s: %d men | Morale %.0f%% | Fortitude %.0f%%" % [display,regiment.men,float(regiment.get("morale",1))*100,float(regiment.get("fortitude",1))*100])
		else:
			rows[id].label.set_meta("character_id","")
			lines.append("Troops: Unknown\nComposition: Unknown\nGeneral: Unknown")
		rows[id].label.text="\n".join(PackedStringArray([str(army.get("name",id))])+unit_lines if show_units and known else lines)
		if not known: rows[id].general.text="General: Unknown"
	for id: String in rows.keys():
		if not active.has(id):rows[id].panel.queue_free();rows.erase(id)

func _style_actions(actions: Control) -> void:
	var keys := ["replenish", "retreat", "stop", "general", "commands", "recruit", "units"]
	var index := 0
	for button: Button in actions.get_children():
		if button.has_meta("peasant_action"):continue
		var key: String=keys[mini(index,keys.size()-1)]
		preload("res://ui/army_action_art.gd").apply(button,key)
		button.expand_icon=true;button.add_theme_constant_override("icon_max_width",36)
		button.accessibility_name=button.text
		button.tooltip_text=button.text
		button.text=""
		button.custom_minimum_size=Vector2(44,44)
		index+=1
