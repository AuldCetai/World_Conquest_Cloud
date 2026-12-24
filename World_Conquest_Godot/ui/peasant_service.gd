extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var stamp: Array=[]
var buttons: Dictionary={}
func configure(host: Control, actions: Control) -> void:
	app=host;name="TemporaryPeasantService"
	for impress in [false,true]:
		var button: Button=app._button(actions,"",func():await app._act("peasant_levy",{"province":_province(),"impress":impress});stamp.clear())
		buttons[impress]=button
		button.name="ImpressPeasants" if impress else "CallCorePeasants"
		button.set_meta("peasant_action",true)
		button.custom_minimum_size=Vector2(44,44)
		button.accessibility_name="Impress 100 peasants (Area)" if impress else "Call 200 core peasants"
		button.icon=app._texture("res://Assets/ui/army_actions/"+("impress" if impress else "levy")+".png")
		button.expand_icon=true;button.add_theme_constant_override("icon_max_width",30)
func _process(_delta: float) -> void:
	if not is_visible_in_tree() or app.state.is_empty():return
	var key: Array=[app.state.get("day",0),_province(),app.state.get("revision",0),app.state.military.get("wars",[]),app.state.get("territory_owner",{}).get(_province()),app.state.get("territory_controller",{}).get(_province())]
	if key==stamp:return
	stamp=key
	var options:=Native.invoke("levy_options",{"province":_province()})
	for impress: bool in buttons:
		var reason:=str(options.get("impress" if impress else "levy",""))
		buttons[impress].disabled=not reason.is_empty()
		buttons[impress].tooltip_text=buttons[impress].accessibility_name+"\n"+(reason if not reason.is_empty() else "Rural inhabitants become temporary Peasant soldiers. Production -15%, local Authority -15 and no further local levy/impressment for five years. Survivors return home when all wars end. Impressment is limited to one 100-man regiment per Area.")

func _province() -> String:
	return str(app._player_army(app.selected_army).get("province", ""))
