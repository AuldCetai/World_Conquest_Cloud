extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var host: Control
var last_day: int=-1
var stamp: String=""
var pending: bool=false
func configure(app: Control) -> void:
	host=app;last_day=int(app.state.day)
	var data:=Native.invoke("actors");stamp=_signature(data)
	app._label(self,"Council - up to three employed advisors")
	if app.map_catalog.get("id","")=="japan_1400":
		app._label(self,"Stewards raise revenue, negotiators reduce infamy and quartermasters lower army upkeep. Individual contributions appear below. A regent temporarily sets aside specialist duties.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	else:
		app._label(self,"Steward: +1% income per ADM+1. Negotiator: extra 0.05 Infamy decay per DIP+1/month. Quartermaster: -1% army upkeep per MIL+1. Bonuses apply while employed, including during assignments.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	app._label(self,"Repeated specialties give 100%, 50%, then 33% of their bonus. Employment costs 25 gold before inflation.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	var specialists := HFlowContainer.new();add_child(specialists)
	var descriptions := {"steward":"Income +1% per ADM+1.","quartermaster":"Army upkeep -1% per MIL+1.","negotiator":"Monthly Infamy decay +0.05 per DIP+1.","factor":"Trade bonus +1 percentage point per DIP+1.","chancellor":"Income +0.5% per ADM+1; monthly Infamy decay +0.025 per DIP+1.","logistician":"Army upkeep -0.5% per MIL+1; trade +0.5 percentage point per ADM+1."}
	for specialty: String in descriptions:
		var hire: Button=app._button(specialists,"Hire " + specialty.capitalize(),func():await app._act("advisor",{"action":"hire","specialty":specialty}))
		hire.disabled=data.employed.size()>=3
		hire.tooltip_text=("Council is full (3/3 advisors).\n" if hire.disabled else "25 gold before inflation.\n")+str(descriptions[specialty])
	for id: String in data.persons:
		var p: Dictionary=data.persons[id]
		if not "advisor" in p.get("roles",[]):continue
		var active: bool=id in data.employed
		var row:=HBoxContainer.new();add_child(row)
		var label: Label=app._label(row,"%s | age %d | ADM %d DIP %d MIL %d\n%s%s" % [p.name,p.age,p.skills.administrative,p.skills.diplomatic,p.skills.military,str(p.get("advisor_trait","Unemployed")).capitalize()," | Assigned: "+str(p.advisor_task) if p.has("advisor_task") else ""])
		preload("res://ui/character_card.gd").bind_person(label,app,id)
		label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;label.size_flags_horizontal=Control.SIZE_EXPAND_FILL
		var button: Button=app._button(row,"Fire" if active else "Employ",func():await app._act("advisor",{"action":"fire" if active else "employ","person":id}))
		button.disabled=not active and data.employed.size()>=3
		if active:
			button.tooltip_text="Firing cancels any current claim assignment without refund. The person remains in court."
		else:
			button.tooltip_text="Council is full (3/3 advisors)." if button.disabled else "Employ for 25 gold before inflation. "+str(descriptions.get(str(p.get("advisor_trait","")),""))
		add_child(HSeparator.new())

func _process(_delta: float) -> void:
	if not is_visible_in_tree() or pending or int(host.state.get("day",0))==last_day:return
	last_day=int(host.state.day);pending=true;host._after_day(self,_refresh_visible)
func _refresh_visible() -> void:
	pending=false
	if is_queued_for_deletion():return
	var data:=Native.invoke("actors")
	if _signature(data)==stamp:return
	for child: Node in get_children():remove_child(child);child.queue_free()
	configure(host)
func _signature(data: Dictionary) -> String:
	var advisors: Dictionary={}
	for id: String in data.get("persons",{}):
		if "advisor" in data.persons[id].get("roles",[]):advisors[id]=data.persons[id]
	return JSON.stringify([data.get("employed",[]),advisors])
