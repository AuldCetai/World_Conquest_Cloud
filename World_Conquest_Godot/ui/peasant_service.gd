extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var stamp: Array=[]
var button: Button
func configure(host: Control, actions: Control) -> void:
	app=host;name="TemporaryPeasantService"
	button=app._button(actions,"",func():await app._act("peasant_levy",{"province":_province(),"impress":true});stamp.clear())
	button.name="ImpressPeasants"
	button.set_meta("peasant_action",true)
	button.custom_minimum_size=Vector2(44,44)
	button.accessibility_name="Impress peasants to replenish Peasant regiments"
	preload("res://ui/army_action_art.gd").apply(button,"impress")
	button.expand_icon=true;button.add_theme_constant_override("icon_max_width",36)
func _process(_delta: float) -> void:
	if not is_visible_in_tree() or app.state.is_empty():return
	var key: Array=[app.state.get("day",0),_province(),app.state.get("revision",0),app.state.military.get("wars",[]),app.selected_army]
	if key==stamp:return
	stamp=key
	var options:=Native.invoke("levy_options",{"province":_province()})
	var reason:=str(options.get("impress",""))
	button.disabled=not reason.is_empty()
	button.tooltip_text="Impress peasants\nRefill all understrength Peasant regiments in your armies at this location to their original sizes. Requires war; ownership and control do not restrict the source province.\nTakes the exact missing troop count from rural population across this Area, including foreign provinces.\nEvery province in the Area: -10% production for five years; Area cannot supply again during that period.\nOwners not participating in your war lose 25 opinion of you per affected province."
	if not reason.is_empty():button.tooltip_text+="\n"+reason
	else:button.tooltip_text+="\nRecruits needed: %d / %d rural inhabitants available." % [options.get("details",{}).get("missing",0),options.get("details",{}).get("available",0)]
func _province() -> String:
	return str(app._player_army(app.selected_army).get("province", ""))
