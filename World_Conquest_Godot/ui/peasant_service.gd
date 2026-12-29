extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var stamp: Array=[]
var buttons: Dictionary={}
func configure(host: Control, actions: Control) -> void:
	app=host;name="TemporaryPeasantService"
	for impress in [false,true]:
		var button: Button=app._button(actions,"",_call.bind(impress))
		buttons[impress]=button
		button.name="ImpressPeasants" if impress else "CallCorePeasants"
		button.set_meta("peasant_action",true)
		button.custom_minimum_size=Vector2(44,44)
		button.accessibility_name="Impress 100 peasants (Area)" if impress else "Call 200 core peasants"
		button.icon=app._texture("res://Assets/ui/army_actions/"+("impress" if impress else "levy")+".png")
		button.expand_icon=true;button.add_theme_constant_override("icon_max_width",30)
func _call(impress: bool) -> void:
	var province := _province()
	if province.is_empty(): return
	stamp.clear()
	await app._act("peasant_levy", {"province": province, "impress": impress})

# The army inspector publishes a new selection after each command or day.
# No frame callback, world scan, or native calls during background advancement.
func refresh(province: String) -> void:
	var key := [app._campaign_generation, app.state.get("day",0), province,
		app.state.get("revision",0), app.state.military.get("wars",[]),
		app.state.get("territory_owner",{}).get(province), app.state.get("territory_controller",{}).get(province)]
	if key==stamp: return
	stamp=key
	var options := {}
	if not province.is_empty():
		options = Native.invoke("levy_options", {"province": province})
	else:
		options = {"impress":"Select one of your armies.", "levy":"Select one of your armies."}
	for impress: bool in buttons:
		var reason:=str(options.get("impress" if impress else "levy",""))
		buttons[impress].disabled=not reason.is_empty()
		buttons[impress].tooltip_text=buttons[impress].accessibility_name+"\n"+(reason if not reason.is_empty() else "Rural inhabitants become temporary Peasant soldiers. Production -15%, local Authority -15 and no further local levy/impressment for five years. Survivors return home when all wars end. Impressment is limited to one 100-man regiment per Area.")

func _province() -> String:
	return str(app._player_army(app.selected_army).get("province", ""))
