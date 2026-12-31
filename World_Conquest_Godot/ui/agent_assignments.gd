extends VBoxContainer
## Agent actions use the shared task registry and native eligibility checks.
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var dialog: AcceptDialog
var role: String
var province_picker: OptionButton
var nation_picker: OptionButton
var exploration_picker: OptionButton
var _basins: OptionButton
var _explore: Button
var _scopes: Array[Button] = []
var _scope := 0
var _frontier: Array[Dictionary] = []
var _revision := -1
var _reveal := false
var missions: VBoxContainer
var last_day: int=-1
var refreshing:=false
func configure(host: Control, agent_role: String, window: AcceptDialog) -> void:
	app=host;role=agent_role;dialog=window;name="AgentAssignments"
	province_picker=_picker("ProvinceTarget","Province",false)
	nation_picker=_picker("NationTarget","Nation",true)
	if role=="priest":
		nation_picker.hide();get_node("NationTargetLabel").hide()
	if role=="adventurer":
		_build_chart()
	if role=="merchant":
		var trade: Button=app._button(self,"Assign and manage trade routes",func():dialog.queue_free();app._open_trade_routes("","",true))
		trade.name="ManageTradeRoutes";trade.alignment=HORIZONTAL_ALIGNMENT_LEFT
	var scroll:=ScrollContainer.new();scroll.custom_minimum_size=Vector2(650,300);scroll.size_flags_vertical=SIZE_EXPAND_FILL;add_child(scroll)
	missions=VBoxContainer.new();missions.size_flags_horizontal=SIZE_EXPAND_FILL;scroll.add_child(missions)
	_refresh()

# Water cannot be selected as a land province. Keep an independent list of
# unrevealed locations touching the observer's chart, never the entire pack.
func _build_chart() -> void:
	var frame := preload("res://ui/campaign_style.gd").frame("strip")
	frame.name = "Chart"
	add_child(frame)
	var body := VBoxContainer.new()
	frame.add_child(body)
	var bar := HBoxContainer.new()
	body.add_child(bar)
	var title: Label = app._label(bar, "Exploration")
	title.add_theme_color_override("font_color", Color("#efce8c"))
	for i in 3:
		var tab: Button = app._button(bar, "", _switch_scope.bind(i))
		tab.name = ["All", "Land", "Sea"][i]
		tab.toggle_mode = true
		tab.focus_mode = Control.FOCUS_NONE
		tab.add_theme_font_size_override("font_size", 15)
		if i == 2: tab.icon = preload("res://ui/economy_style.gd")._icon_texture("ship", 17)
		_scopes.append(tab)
	_basins = OptionButton.new()
	_basins.name = "Basin"
	_basins.fit_to_longest_item = false
	_basins.size_flags_horizontal = SIZE_EXPAND_FILL
	_basins.tooltip_text = "Choose a sea or ocean bordering your charts."
	_basins.item_selected.connect(func(_i: int): app._after_day(self, _switch_scope.bind(2)))
	bar.add_child(_basins)
	var row := HBoxContainer.new()
	body.add_child(row)
	exploration_picker = OptionButton.new()
	exploration_picker.name = "ExplorationTarget"
	exploration_picker.size_flags_horizontal = SIZE_EXPAND_FILL
	exploration_picker.fit_to_longest_item = false
	exploration_picker.item_selected.connect(func(_i: int): app._after_day(self, _refresh))
	row.add_child(exploration_picker)
	_explore = app._button(row, "Explore", _dispatch, false)
	_explore.disabled = true
	_explore.name = "Task_explore"
	_explore.custom_minimum_size.x = 114

func _dispatch() -> void:
	var target := _target(exploration_picker)
	if not _explore.disabled and not target.is_empty(): app._after_day(self, _perform.bind("explore", target))

func _chart_changed() -> bool:
	return role == "adventurer" and (_revision != int(app.state.get("revision", 0)) or
		_reveal != bool(app.state.get("developer", {}).get("reveal_map", false)))

func _survey() -> void:
	_revision = int(app.state.get("revision", 0))
	_reveal = bool(app.state.get("developer", {}).get("reveal_map", false))
	var visibility: Dictionary = app.state.get("visibility", {})
	var places: Dictionary = app.world_map.data.provinces
	var found := {}
	var basins := {}
	var sea_count := 0
	_frontier.clear()
	if not _reveal:
		for id: String in visibility:
			if int(visibility[id]) == 0: continue
			for neighbor: String in places.get(id, {}).get("neighbors", []):
				if int(visibility.get(neighbor, 0)) != 0 or found.has(neighbor) or not places.has(neighbor): continue
				found[neighbor] = true
				var p: Dictionary = places[neighbor]
				var water := bool(p.get("water", false))
				var basin := str(p.get("sea_basin", p.get("region", "Other waters"))) if water else ""
				if water:
					if basin.is_empty(): basin = "Other waters"
					basins[basin] = true
					sea_count += 1
				_frontier.append({"id":neighbor, "title":str(p.get("name", neighbor)), "basin":basin})
	_frontier.sort_custom(func(a: Dictionary, b: Dictionary):
		var order := str(a.title).naturalnocasecmp_to(str(b.title))
		return a.id < b.id if order == 0 else order < 0)
	_scopes[0].text = "All  %d" % _frontier.size()
	_scopes[1].text = "Land  %d" % (_frontier.size() - sea_count)
	_scopes[2].text = "Sea  %d" % sea_count
	var previous := _target(_basins)
	var names := basins.keys()
	names.sort()
	_basins.clear()
	_add(_basins, "All waters", "")
	for basin: String in names:
		_add(_basins, basin, basin)
		if previous == basin: _basins.select(_basins.item_count - 1)
	_basins.disabled = names.is_empty()
	_filter_chart()

func _switch_scope(index: int) -> void:
	_scope = index
	_filter_chart()
	_refresh()

func _filter_chart() -> void:
	for i in _scopes.size(): _scopes[i].set_pressed_no_signal(i == _scope)
	_basins.visible = _scope == 2
	_basins.tooltip_text = "Choose a sea or ocean bordering your charts.\n"+_basins.text
	var basin := _target(_basins) if _scope == 2 else ""
	var previous := _target(exploration_picker)
	exploration_picker.clear()
	for row: Dictionary in _frontier:
		var water := not str(row.basin).is_empty()
		if (_scope == 1 and water) or (_scope == 2 and not water): continue
		if not basin.is_empty() and row.basin != basin: continue
		var text := str(row.title)
		if _scope == 0: text += "   ·   Sea" if water else "   ·   Land"
		_add(exploration_picker, text, row.id)
		if row.id == previous: exploration_picker.select(exploration_picker.item_count - 1)
	exploration_picker.disabled = exploration_picker.item_count == 0
	if exploration_picker.disabled:
		_add(exploration_picker, "Map revealed · no survey needed" if _reveal else "No uncharted neighbours", "")

func _add(picker: OptionButton, text: String, id: String) -> void:
	picker.add_item(text);picker.set_item_metadata(picker.item_count-1,id)
func _empty(picker: OptionButton) -> void:
	if picker.item_count==0:_add(picker,"No eligible destination","");picker.disabled=true
func _picker(id: String,title: String,nations: bool) -> OptionButton:
	var label: Label=app._label(self,title);label.name=id+"Label"
	var picker:=OptionButton.new();picker.name=id;picker.fit_to_longest_item=false;picker.size_flags_horizontal=SIZE_EXPAND_FILL;add_child(picker)
	if nations:
		var known: Dictionary = {}
		for province_id: String in app.state.get("visibility", {}):
			if int(app.state.visibility[province_id]) > 0: known[str(app.world_map.data.owner(province_id))] = true
		for tag: String in app.state.countries:
			if not known.has(tag): continue
			if tag in ["Neutral",str(app.state.player_tag)] or app.state.countries[tag].get("eliminated",false):continue
			var c: Dictionary=app.state.countries[tag]
			_add(picker,str(c.get("short_name",c.get("name",tag))),tag)
	else:
		for location: String in app.state.get("visibility",{}):
			if int(app.state.visibility[location])==0:continue
			var p: Dictionary=app.world_map.data.provinces.get(location,{})
			if p.get("water",false) or p.get("impassable",false):continue
			_add(picker,str(p.get("name",location)),location)
			if location==app.selected_province:picker.select(picker.item_count-1)
	_empty(picker);picker.item_selected.connect(func(_i: int):_refresh())
	return picker
func _target(picker: OptionButton) -> String:
	return str(picker.get_item_metadata(picker.selected)) if is_instance_valid(picker) and picker.selected>=0 else ""
func _refresh() -> void:
	if not is_instance_valid(missions):return
	last_day=int(app.state.day)
	if _chart_changed(): _survey()
	for child: Node in missions.get_children():missions.remove_child(child);child.queue_free()
	var province:=_target(province_picker);var nation:=_target(nation_picker)
	var local:=Native.invoke("actors",{"target":province});var foreign: Dictionary=Native.invoke("actors",{"target":nation}) if role!="priest" else local
	var available:=int(local.get("summary",{}).get(role,{}).get("available",0))
	app._label(missions,"Available: %d / %d" % [available,int(local.get("summary",{}).get(role,{}).get("max",1))])
	for kind: String in local.get("options",{}):
		var spec: Dictionary=local.options[kind]
		if spec.get("role")!=role or spec.get("internal",false):continue
		var destination:=nation if kind in ["improve_relations","build_spy_network","steal_technology","assassinate_ruler"] else _target(exploration_picker) if kind=="explore" else province
		var quote: Dictionary=foreign.options.get(kind,{}) if destination==nation and not nation.is_empty() else local.options.get(kind,{})
		if kind=="explore":quote=Native.invoke("actors",{"target":destination}).get("options",{}).get(kind,{})
		var reason:=str(quote.get("reason","Choose a destination."))
		var details:=str(spec.get("description",""))+"\nBase gold: %s. Base duration: %s days." % [spec.get("gold",0),spec.get("days",0)]
		if kind=="build_spy_network":details=str(spec.get("description",""))+"\nBase gold: %s. Ongoing assignment; recall to release the agent." % spec.get("gold",0)
		if kind=="colonize":
			var terms: Dictionary=quote.get("settlement",{})
			details=str(spec.get("description",""))
			if terms.has("required"):details+="\nSettlers  %d / %d" % [terms.sent,terms.required]
			if terms.has("days"):details+="  ·  ~%d days by %s via %s" % [terms.days,"sea" if terms.sea else "land",terms.source_name]
			if terms.has("cost"):details+="\n%.2f gold at dispatch" % terms.cost
			if terms.has("paid"):details+="\nPaid %.2f gold" % terms.paid
			if terms.get("active",false) and not str(terms.reason).is_empty():reason="Paused. "+str(terms.reason)
		if available<=0 and reason.is_empty():reason="No available "+app._agent_role_name(role)+"."
		if destination.is_empty():reason="Choose a destination."
		if kind == "explore":
			exploration_picker.tooltip_text = exploration_picker.text
			_explore.disabled = not reason.is_empty()
			_explore.tooltip_text = "Survey one district or sea zone adjoining your chart.\nBase gold: %s. Base duration: %s days.\nSpeed depends on policy and the assigned agent." % [spec.get("gold", 0),spec.get("days", 0)]
			if not reason.is_empty(): _explore.tooltip_text += "\n"+reason
			continue
		var button: Button=app._button(missions,str(spec.name),func():app._after_day(self,_perform.bind(kind,destination)))
		button.name="Task_"+kind;button.alignment=HORIZONTAL_ALIGNMENT_LEFT;button.disabled=not reason.is_empty()
		button.tooltip_text=details+"\n"+reason
	if role=="adventurer":
		var claim: Dictionary=Native.invoke("inspect",{"province":province}).get("project_actions",{}).get("claim",{})
		var button: Button=app._button(missions,"Fabricate claim",func():app._after_day(self,_perform.bind("fabricate_claim",province)))
		button.name="Task_fabricate_claim";button.alignment=HORIZONTAL_ALIGNMENT_LEFT;button.disabled=not claim.get("ok",false) or available<=0
		button.tooltip_text=str(claim.get("message","Requires an explored foreign province and a free Adventurer."))
	for id: String in local.get("tasks",{}):
		var task: Dictionary=local.tasks[id]
		if task.get("role")!=role:continue
		var destination:=str(app.world_map.data.provinces.get(str(task.target),{}).get("name",app.state.countries.get(str(task.target),{}).get("short_name",task.target)))
		var cancel: Button=app._button(missions,"Recall: %s - %s" % [task.type.replace("_"," "),destination],func():app._after_day(self,_cancel.bind(id)))
		cancel.name="Recall_"+id;cancel.alignment=HORIZONTAL_ALIGNMENT_LEFT
func _perform(kind: String,target: String) -> void:
	if kind=="fabricate_claim":
		dialog.queue_free();app._select_province(target);app._choose_claim_advisor();return
	dialog.queue_free()
	app._act("agent_task",{"type":kind,"target":target})
func _cancel(id: String) -> void:
	dialog.queue_free();app._act("agent_task",{"action":"cancel","task":id})
func _process(_delta: float) -> void:
	if refreshing or not is_visible_in_tree() or not is_instance_valid(app) or (int(app.state.get("day",0))==last_day and not _chart_changed()):return
	refreshing=true;app._after_day(self,_refresh_day)
func _refresh_day() -> void:
	refreshing=false
	if not is_queued_for_deletion():_refresh()
