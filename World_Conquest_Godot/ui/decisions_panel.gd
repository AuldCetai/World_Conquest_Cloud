extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const Gate=preload("res://ui/value_requirements.gd")
var host: Control
var last_context: String=""
var stamp: String=""
var pending: bool=false
func configure(app: Control) -> void:
	host=app;last_context=_context()
	var data:=Native.invoke("actors");stamp=_signature(data);var country:=Native.invoke("country")
	for id: String in data.decisions:
		var spec: Dictionary=data.decisions[id]
		if not spec.get("visible",true):continue
		var row:=HBoxContainer.new();add_child(row)
		var button: Button=app._button(row,str(spec.name),func():await app._act("decision",{"decision":id}))
		button.custom_minimum_size=Vector2(280,36)
		button.icon=app._texture("res://Assets/ui/laws/administration.png");button.expand_icon=true;button.add_theme_constant_override("icon_max_width",24)
		button.disabled=not str(spec.reason).is_empty()
		button.tooltip_text="%s\nRequirements: %d owned provinces; %s base gold; %s base prestige.\n%s\n%s" % [spec.get("description",""),spec.get("min_owned",0),spec.get("gold",0),spec.get("prestige",0),"Own: "+", ".join(spec.get("owned_provinces",[])) if spec.has("owned_provinces") else "",spec.reason]+Gate.describe(spec,country.rules.axes)
		if spec.has("formed_tag"):button.tooltip_text += "\nFormable category: "+str(spec.get("formation_category","plausible")).capitalize()+". Adopts the new national name and map color."
		if spec.get("requires_shogun",false):button.tooltip_text += "\nHold the shogunal title and own at least75% of habitable Japanese land provinces. Sea and impassable locations do not count."
		var label: Label=app._label(row,str(spec.reason) if not str(spec.reason).is_empty() else "Available")
		label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;label.size_flags_horizontal=Control.SIZE_EXPAND_FILL
		add_child(HSeparator.new())

func _process(_delta: float) -> void:
	if not is_instance_valid(host) or not is_visible_in_tree() or pending:return
	var context:=_context()
	if context==last_context:return
	last_context=context;pending=true;host._after_day(self,_refresh_visible)
func _refresh_visible() -> void:
	pending=false
	if is_queued_for_deletion():return
	var data:=Native.invoke("actors")
	if _signature(data)==stamp:return
	for child: Node in get_children():remove_child(child);child.queue_free()
	configure(host)
func _signature(data: Dictionary) -> String:
	return JSON.stringify(data.get("decisions",{}))

func _context() -> String:
	var tag:=str(host.state.get("player_tag",""))
	var country: Dictionary=host.state.get("countries",{}).get(tag,{})
	return str([host.state.get("day",0),tag,country.get("capital","")])
