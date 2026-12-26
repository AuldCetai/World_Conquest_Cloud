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
var times: HBoxContainer
var pages: HBoxContainer
var previous: Button
var following: Button
var page_label: Label
var damage_log: Control
var landscape: TextureRect
var landscape_path := ""

func configure(host: Control, id: String, data: Dictionary) -> void:
	app = host; province = id
	landscape = TextureRect.new()
	landscape.name = "BattlefieldPainting"
	landscape.custom_minimum_size = Vector2(0, 130)
	landscape.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	landscape.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	landscape.mouse_filter = Control.MOUSE_FILTER_STOP
	add_child(landscape)
	caption = app._label(self,"")
	times = HBoxContainer.new(); add_child(times)
	var factors_by_time: Dictionary = Native.read_json("res://data/content/battle_rules.json").get("time_of_day_factors",{})
	for time: String in ["Morning", "Noon", "Dusk"]:
		var icon := TextureRect.new(); icon.name = time + "Icon"
		icon.texture = app._texture("res://Assets/ui/battle/" + time.to_lower() + ".png")
		icon.custom_minimum_size = Vector2(32,32); icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.mouse_filter = Control.MOUSE_FILTER_STOP
		var factors: Dictionary = factors_by_time.get(time,{})
		icon.tooltip_text = time + ": one daily combat resolution. " + ("40%" if time == "Noon" else "30%") + " selection chance.\nAttack modifiers:"
		for unit: String in factors: icon.tooltip_text += "\n%s: %+.0f%%" % [unit, (float(factors[unit])-1.0)*100.0]
		times.add_child(icon); time_icons[time] = icon
	board = preload("res://ui/battle_board.gd").new(); add_child(board)
	pages = HBoxContainer.new(); add_child(pages)
	previous = app._button(pages,"Previous reserve/retreated page",func(): _turn_page(-1))
	page_label = app._label(pages)
	page_label.hide()
	following = app._button(pages,"Next reserve/retreated page",func(): _turn_page(1))
	history = app._label(self,""); history.mouse_filter = Control.MOUSE_FILTER_STOP; history.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	damage_log = preload("res://ui/japan_combat_log.gd").new()
	add_child(damage_log)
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
	var location: Dictionary = app.map_catalog.provinces.get(province, {})
	var battle_time := str(data.battle.get("time_of_day", ""))
	if battle_time.is_empty():
		# Phased battles have no mechanical time-of-day. Pick stable scenery only;
		# never consume the simulation RNG or alter combat rolls/modifiers.
		battle_time = ["Dawn", "Noon", "Dusk"][posmod((province + str(data.battle.get("start_day", 0))).hash(), 3)]
	var art := preload("res://ui/battlefield_art.gd")
	var path := art.scene_path(str(location.get("terrain", "Plains")), str(location.get("vegetation", "Grassland")), battle_time, province + str(data.battle.get("start_day", 0)))
	if path != landscape_path:
		landscape_path = path
		landscape.texture = art.painting(path)
	landscape.tooltip_text = "%s / %s / %s" % [location.get("terrain", "Plains"), location.get("vegetation", "Grassland"), "Dawn" if battle_time == "Morning" else battle_time]
	var phased: bool = data.battle.get("combat_mode","") == "japan_phases"
	times.visible = not phased
	board.update_report(app,data)
	damage_log.update_report(app,data)
	caption.visible = not phased
	history.visible = not phased
	if phased:
		_show_phase(data.battle)
		return
	caption.text="%s | Day %s | One daily resolution (%s). Front 2/5/2, artillery back." % [data.battle.get("status",""),str(last_day),data.battle.get("time_of_day","Not yet fought")]
	for time: String in time_icons: time_icons[time].modulate = Color.WHITE if time == data.battle.get("time_of_day") else Color(0.5,0.5,0.5,1)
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
	history.text=text+"Stratagems counter one another. Each side keeps its founding general."

func _turn_page(step: int) -> void:
	board.page = maxi(0, board.page + step)
	if board.phased:
		_update_pages()
	board.queue_redraw()

func _update_pages() -> void:
	pages.visible = board.page_count > 1
	board.page = mini(board.page, board.page_count - 1)
	if not pages.visible:
		return
	pages.alignment = BoxContainer.ALIGNMENT_CENTER
	previous.text = "Previous"
	following.text = "Next"
	previous.disabled = board.page == 0
	following.disabled = board.page == board.page_count - 1
	page_label.show()
	page_label.text = "Reserves and withdrawals    %d / %d" % [board.page + 1, board.page_count]

func _show_phase(battle: Dictionary) -> void:
	_update_pages()
	var phase := str(battle.get("phase",""))
	var length := int(battle.get("phase_length",3))
	var day := int(battle.get("phase_day",0))
	caption.tooltip_text = "Fire and Shock alternate every %d days. Each side rolls one die from 0 to 9 at the start of the phase.\nThe roll stays fixed until the phase changes. Losses and morale update each day." % length
	if day > 0 and phase in ["Fire","Shock"]:
		var next := "Shock" if phase == "Fire" else "Fire"
		caption.text = "%s    ·    Day %d of %d      |      Battle day %d      |      %s %s" % [
			phase, day, length, int(battle.get("combat_days",day)), next,
			"tomorrow" if day == length else "in %d days" % (length - day + 1)]
	elif board.report.get("public_only",false):
		caption.text = "Battle in progress"
	else:
		caption.text = "Deploying    ·    Fire begins on the first day"
