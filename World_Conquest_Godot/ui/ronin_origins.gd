extends HFlowContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var army_id: String
func configure(host: Control, army: String) -> void:
	app=host;army_id=army;name="RoninOrigins"
	var response:=Native.invoke("army_contracts",{"army":army})
	visible=not response.get("contracts",[]).is_empty()
	for contract: Dictionary in response.get("contracts",[]):
		var button: Button=app._button(self,"",func():app._open_nation_management("Diplomacy",str(contract.origin)))
		button.name=str(contract.id);button.icon=app.world_map.data.flag(str(contract.origin))
		button.expand_icon=true;button.add_theme_constant_override("icon_max_width",40);button.custom_minimum_size=Vector2(52,36)
		button.tooltip_text=str(contract.origin_name)+" retainers · "+str(contract.contract)+("\nRight-click to inspect the restoration pledge." if contract.contract=="promise" else "\nPaid service. Commander cannot be changed.")
		if contract.contract=="promise":
			button.mouse_entered.connect(func():_highlight(str(contract.id)))
			button.mouse_exited.connect(_clear_highlight)
			button.tree_exiting.connect(_clear_highlight)
		button.gui_input.connect(func(event: InputEvent):
			if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_RIGHT and contract.contract=="promise":
				button.accept_event();_show_targets(str(contract.id)))
func _show_targets(company: String) -> void:
	var response:=Native.invoke("ronin_targets",{"army":army_id,"company":company})
	if not response.get("ok",false):return
	var previous:=app.get_node_or_null("RoninPledge")
	if is_instance_valid(previous):previous.hide();app.remove_child(previous);previous.queue_free()
	var body: VBoxContainer=app._dialog("Restoration pledge · "+str(response.get("origin_name","")))
	body.get_meta("dialog").name="RoninPledge"
	app._label(body,"An occupied origin core must be liberated within twelve months of the first occupation. Click a province to inspect its location.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	for province: Dictionary in response.get("provinces",[]):
		app._button(body,str(province.name),func():app._select_province(str(province.id));app.world_map.focus_province(str(province.id));body.get_meta("dialog").queue_free())
	if response.get("provinces",[]).is_empty():app._label(body,"No surviving origin cores.")
	preload("res://ui/popup_layout.gd").show_body(body)

func _highlight(company: String) -> void:
	var response:=Native.invoke("ronin_targets",{"army":army_id,"company":company})
	var ids: Array[String]=[]
	for province: Dictionary in response.get("provinces",[]):ids.append(str(province.id))
	app.world_map.highlight_layer.restoration_ids=ids
	app.world_map.highlight_layer.queue_redraw()
func _clear_highlight() -> void:
	if not is_instance_valid(app) or not is_instance_valid(app.world_map):return
	app.world_map.highlight_layer.restoration_ids.clear()
	app.world_map.highlight_layer.queue_redraw()
