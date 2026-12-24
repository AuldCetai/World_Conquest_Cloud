extends VBoxContainer
## Agent actions use the shared task registry and native eligibility checks.
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var dialog: AcceptDialog
var role: String
var province_picker: OptionButton
var nation_picker: OptionButton
var exploration_picker: OptionButton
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
		exploration_picker=OptionButton.new();exploration_picker.name="ExplorationTarget"
		app._label(self,"Exploration destination");add_child(exploration_picker)
		var candidates: Dictionary={}
		for id: String in app.state.get("visibility",{}):
			if int(app.state.visibility[id])==0:continue
			for neighbor: String in app.world_map.data.provinces.get(id,{}).get("neighbors",[]):
				if int(app.state.visibility.get(neighbor,0))==0:candidates[neighbor]=true
		for id: String in candidates:_add(exploration_picker,str(app.world_map.data.provinces.get(id,{}).get("name",id)),id)
		_empty(exploration_picker);exploration_picker.item_selected.connect(func(_i: int):_refresh())
	if role=="merchant":
		var trade: Button=app._button(self,"Assign and manage trade routes",func():dialog.queue_free();app._open_trade_routes("","",true))
		trade.name="ManageTradeRoutes";trade.alignment=HORIZONTAL_ALIGNMENT_LEFT
	var scroll:=ScrollContainer.new();scroll.custom_minimum_size=Vector2(650,300);scroll.size_flags_vertical=SIZE_EXPAND_FILL;add_child(scroll)
	missions=VBoxContainer.new();missions.size_flags_horizontal=SIZE_EXPAND_FILL;scroll.add_child(missions)
	_refresh()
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
		if kind in ["build_spy_network","colonize"]:details=str(spec.get("description",""))+"\nBase gold: %s. Ongoing assignment; recall to release the agent." % spec.get("gold",0)
		if available<=0:reason="No available "+app._agent_role_name(role)+"."
		if destination.is_empty():reason="Choose a destination."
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
	if refreshing or not is_visible_in_tree() or not is_instance_valid(app) or int(app.state.get("day",0))==last_day:return
	refreshing=true;app._after_day(self,_refresh_day)
func _refresh_day() -> void:
	refreshing=false
	if not is_queued_for_deletion():_refresh()
