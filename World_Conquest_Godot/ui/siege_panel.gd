extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var app: Control
var province: String
var dialog: AcceptDialog
var facts: Label
var progress: ProgressBar
var sides: HBoxContainer
var withdraw: Button
var armies: Array=[]
var last_day:=-1
func configure(host: Control,id: String,window: AcceptDialog,initial: Dictionary={}) -> void:
	app=host;province=id;dialog=window
	sides=HBoxContainer.new();add_child(sides)
	progress=ProgressBar.new();progress.name="SiegeProgress";progress.custom_minimum_size.y=26;add_child(progress)
	facts=app._label(self);facts.name="SiegeDetails";facts.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	withdraw=app._button(self,"Withdraw besieging armies",func():
		for key: String in armies:await app._act("retreat",{"army":key})
		refresh())
	withdraw.name="WithdrawSiege"
	if initial.get("ok",false):
		last_day=int(app.state.get("day",0));_display(initial.siege)
	else:refresh()
func _process(_delta: float) -> void:
	if int(app.state.get("day",0))!=last_day and not app._advancing:refresh()
func refresh() -> void:
	if is_queued_for_deletion():return
	last_day=int(app.state.get("day",0))
	var response:=Native.invoke("siege_report",{"province":province})
	if not response.get("ok",false):dialog.hide();dialog.queue_free();return
	_display(response.siege)
func _display(siege: Dictionary) -> void:
	if sides.get_child_count()==0:
		app._nation_flag(sides,str(siege.owner))
		app._label(sides,"Besieging  /  Defending")
		app._nation_flag(sides,str(siege.defender))
	progress.value=float(siege.get("progress",0))
	var fortified:=bool(siege.get("fortified",false))
	var text:="Fortified siege" if fortified else "Unfortified occupation (3 days)"
	text+="\nDuration: %d days | Progress: %.1f%%" % [siege.get("elapsed_days",0),progress.value]
	text+="\nBesiegers: %s | Garrison: %s" % [str(siege.men) if siege.get("men")!=null else "Unknown",str(siege.garrison) if siege.get("garrison")!=null else "Unknown"]
	if fortified:
		text+="\nSupply: %.0f%% | %s" % [siege.get("supply",100),"Blockaded" if siege.get("blockaded",false) else "Supplied"]
		text+="\nNext siege phase: %d days | Last D10: %s | Last advance: +%.1f%%" % [siege.get("days_to_phase",7),str(siege.get("roll","-")),siege.get("last_gain",0)]
		if siege.get("status")=="insufficient_manpower":text+="\nProgress halted: requires %d besiegers." % siege.get("minimum_men",1000)
	facts.text=text
	facts.tooltip_text="Fortified sieges advance every seven active days. D10, artillery, siege leadership, blockade, sabotage and Great Wall defenses affect progress. Below 1,000 besiegers progress stalls. Troop attrition settles monthly."
	armies=siege.get("own_armies",[]);withdraw.visible=not armies.is_empty()
