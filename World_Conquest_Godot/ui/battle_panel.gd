extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var province: String
var last_day := -1
var queued := false
var time_icons: Dictionary = {}
var caption: Label
var board: Control
var history: Label

func configure(host: Control, id: String, data: Dictionary) -> void:
	app = host; province = id
	caption = app._label(self,"")
	var times := HBoxContainer.new(); add_child(times)
	for time: String in ["Morning", "Noon", "Dusk"]:
		var icon := TextureRect.new(); icon.name = time + "Icon"
		icon.texture = app._texture("res://assets/ui/battle/" + time.to_lower() + ".svg")
		icon.custom_minimum_size = Vector2(32,32); icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.mouse_filter = Control.MOUSE_FILTER_STOP
		var factors: Dictionary = Native.read_json("res://data/content/battle_rules.json").get("time_of_day_factors",{}).get(time,{})
		icon.tooltip_text = time + ": one daily combat resolution. " + ("40%" if time == "Noon" else "30%") + " selection chance.\nAttack modifiers:"
		for unit: String in factors: icon.tooltip_text += "\n%s: %+.0f%%" % [unit, (float(factors[unit])-1.0)*100.0]
		times.add_child(icon); time_icons[time] = icon
	board = preload("res://ui/battle_board.gd").new(); add_child(board)
	var pages := HBoxContainer.new(); add_child(pages)
	app._button(pages,"Previous reserve/retreated page",func(): board.page=maxi(0,board.page-1);board.queue_redraw())
	app._button(pages,"Next reserve/retreated page",func(): board.page+=1;board.queue_redraw())
	history = app._label(self,""); history.mouse_filter = Control.MOUSE_FILTER_STOP; history.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_apply(data)

func _process(_delta: float) -> void:
	if not queued and app.state.get("day",0)!=last_day:
		queued=true; app._after_day(self,_refresh)

func _refresh() -> void:
	queued=false
	if not is_inside_tree() or is_queued_for_deletion(): return
	if not is_instance_valid(app._battle_dialog) or not app._battle_dialog.is_ancestor_of(self):return
	var data := preload("res://ui/native_campaign.gd").invoke("battle_report",{"province":province})
	if data.get("ok",false) and data.get("battle",{}).get("status")=="active": _apply(data)
	else:app._close_battle();return

func _apply(data: Dictionary) -> void:
	last_day=int(app.state.get("day",0))
	caption.text="%s | Day %s | One daily resolution (%s). Front 2/5/2, artillery back." % [data.battle.get("status",""),str(last_day),data.battle.get("time_of_day","Not yet fought")]
	for time: String in time_icons: time_icons[time].modulate = Color.WHITE if time == data.battle.get("time_of_day") else Color(0.5,0.5,0.5,1)
	board.update_report(app,data)
	var text := ""
	var rounds: Array=data.battle.get("history",[])
	for i in range(maxi(0,rounds.size()-3),rounds.size()):
		var row: Dictionary=rounds[i]
		var casualties := PackedStringArray()
		for tag: String in row.get("losses",{}): casualties.append("%s %d" % [app.map_catalog.countries.get(tag,{}).get("short_name",tag),int(row.losses[tag])])
		text+="%s: %d rolls; losses: %s\n" % ["Day %s, %s" % [row.get("day",0), row.get("time_of_day",row.get("round",""))],int(row.get("rolls",0)),", ".join(casualties)]
	for rout: Dictionary in data.battle.get("routs",[]): text += "Rout: %s lost %d (10%% of pre-battle strength, capped by survivors).\n" % [rout.army,rout.loss]
	history.tooltip_text="Latest phase: potential damage from individual D10 rolls (actual casualties are capped by surviving strength)."
	if not rounds.is_empty():
		var dice: Array=rounds[-1].get("dice",[])
		for roll: Dictionary in dice.slice(0,12): history.tooltip_text+="\n%s: D10 %d -> %d potential damage" % [roll.get("unit",""),int(roll.get("die",0)),int(roll.get("damage",0))]
	history.text=text+"Stratagems counter one another. Only founding generals contribute.\nTODO: general levels, new abilities, preferred stratagems and death effects."
