extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var day:=-1
var pending:=false
func configure(host: Control) -> void:
 app=host;name="ImperialCourt";refresh()
func _process(_delta: float) -> void:
 if is_visible_in_tree() and not pending and day!=int(app.state.get("day",0)):
  pending=true;app._after_day(self,refresh)
func refresh() -> void:
 pending=false;day=int(app.state.get("day",0))
 for child in get_children():remove_child(child);child.queue_free()
 var data:=Native.invoke("imperial_court")
 app._label(self,"Imperial Court").add_theme_font_size_override("font_size",22)
 var emperor:=Native.invoke("character",{"person":str(data.get("emperor",""))})
 if emperor.get("ok",false):
  var person: Dictionary=emperor.person
  var label: Label=app._label(self,"Emperor: "+str(person.name))
  preload("res://ui/character_card.gd").bind_person(label,app,str(person.id))
 var holder: String=str(data.get("holder",""))
 app._label(self,"Shogun: "+str(app.state.countries.get(holder,{}).get("short_name",holder if not holder.is_empty() else "Vacant")))
 app._label(self,"Your imperial support: %.1f / 100" % float(data.get("support",0)))
 var buttons:=HFlowContainer.new();add_child(buttons)
 for entry: Array in [["Sponsor an audience","influence","influence_reason"],["Petition for the shogunate","petition","petition_reason"]]:
  var button: Button=app._button(buttons,entry[0],func():await app._act("imperial_order",{"action":entry[1]});refresh())
  var reason: String=str(data.get(entry[2],""));button.disabled=not reason.is_empty()
  button.tooltip_text=reason if not reason.is_empty() else ("25 gold before inflation and 5 prestige. Gain support based on diplomacy and Infamy; once every three months." if entry[1]=="influence" else "At least 60 support, 10 above the incumbent, and 25 prestige. Costs 20 prestige. Appointments are separated by a year.")
 app._label(self,"Court support fades by 0.5 each month. The title follows imperial appointment, independently of Kyoto's occupation.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 for row: Dictionary in data.get("standings",[]):app._label(self,"%s: %.1f" % [row.name,float(row.support)])
