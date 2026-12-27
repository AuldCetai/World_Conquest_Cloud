extends VBoxContainer

func configure(app: Control, report: Dictionary) -> void:
	var declaration: Dictionary = report.get("declaration", {})
	app._label(self, "Casus belli: " + str(declaration.get("cb", "Unknown")))
	for side: String in ["attackers", "defenders"]:
		app._label(self, side.capitalize())
		for tag: String in declaration.get(side, []):
			var row := VBoxContainer.new()
			add_child(row)
			app._nation_flag(row, tag)
			var info: Dictionary = report.get("participants", {}).get(tag, {})
			var text := "Combat casualties: %s\nArmy: %s · Manpower: %s · Exhaustion: %s" % [_known(info.get("casualties")),
				_known(info.get("men")), _known(info.get("manpower")), _known(info.get("war_exhaustion"))]
			app._label(row, text)
	app._label(self,"Battle history")
	var header:=_row("BattleHistoryHeader")
	for index in COLUMNS.size():_cell(app,header,["Province","Days","Att.","Losses","-","Losses","Def.","Warscore"][index],index)
	var battles: Array=report.get("battle_history",[]).duplicate()
	battles.sort_custom(func(a: Dictionary,b: Dictionary):return int(a.get("end_day",0))>int(b.get("end_day",0)))
	if battles.is_empty():app._label(self,"No completed battle reports recorded.")
	var battle_index:=0
	for battle: Dictionary in battles:
		var row:=_row("BattleHistoryRow%d" % battle_index)
		battle_index+=1
		var id:=str(battle.get("province",""))
		var province_name:=str(app.map_catalog.provinces.get(id,{}).get("name",id))
		var start:=int(battle.get("start_day",0));var end:=int(battle.get("end_day",start))
		var place:=_cell(app,row,province_name,0)
		place.tooltip_text=province_name
		var duration:=_cell(app,row,str(maxi(1,end-start+1)),1)
		duration.tooltip_text="Battle duration in days (inclusive): %d-%d" % [start,end]
		_flag(app,row,_lead_tag(battle,declaration,"attacker"),"attacker",battle,2)
		var attackers:=_cell(app,row,str(battle.get("attacker_losses",0)),3)
		attackers.tooltip_text=_loss_tooltip(app,battle,"attacker")
		_cell(app,row,"-",4)
		var defenders:=_cell(app,row,str(battle.get("defender_losses",0)),5)
		defenders.tooltip_text=_loss_tooltip(app,battle,"defender")
		_flag(app,row,_lead_tag(battle,declaration,"defender"),"defender",battle,6)
		var score:=_cell(app,row,"%+.2f" % battle.get("warscore_change",0),7)
		score.add_theme_color_override("font_color",Color("#c8af79") if battle.get("inconclusive",false) else Color("#6fd18a") if battle.get("attacker_won",false) else Color("#f2796e"))
		score.tooltip_text="Inconclusive" if battle.get("inconclusive",false) else "Attacker victory" if battle.get("attacker_won",false) else "Defender victory"
		score.tooltip_text+="\nActual battle-score change, from the battle attacker's perspective."

const COLUMNS: Array[int]=[200,50,42,90,12,90,42,90]
const CELL_NAMES: Array[String]=["Province","Duration","AttackerFlag","AttackerLosses","LossSeparator","DefenderLosses","DefenderFlag","Warscore"]
func _row(key: String) -> HBoxContainer:
	var row:=HBoxContainer.new();row.name=key
	row.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	row.add_theme_constant_override("separation",12)
	add_child(row)
	return row
func _cell(app: Control,row: HBoxContainer,value: String,index: int) -> Label:
	var label: Label=app._label(row,value)
	label.name=CELL_NAMES[index]
	label.custom_minimum_size.x=COLUMNS[index]
	label.clip_text=true
	label.mouse_filter=Control.MOUSE_FILTER_STOP
	if index==0:label.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	else:label.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT if index in [1,3,5,7] else HORIZONTAL_ALIGNMENT_CENTER
	return label
func _lead_tag(battle: Dictionary,declaration: Dictionary,side: String) -> String:
	var explicit:=str(battle.get(side+"_tag",""))
	if not explicit.is_empty():return explicit
	# Older histories have casualty parties but no recorded founding nation.
	var parties: Dictionary=battle.get(side+"_breakdown",{})
	for candidate: String in [str(declaration.get(side,"")),str(declaration.get("attacker","")),str(declaration.get("defender",""))]:
		if parties.has(candidate):return candidate
	return str(parties.keys()[0]) if not parties.is_empty() else ""
func _loss_tooltip(app: Control,battle: Dictionary,side: String) -> String:
	var lines:=PackedStringArray([side.capitalize()+" losses: %d" % int(battle.get(side+"_losses",0))])
	for tag: String in battle.get(side+"_breakdown",{}):
		lines.append("%s: %d" % [app.state.countries.get(tag,app.map_catalog.countries.get(tag,{})).get("short_name",tag),battle[side+"_breakdown"][tag]])
	return "\n".join(lines)
func _flag(app: Control,row: HBoxContainer,tag: String,side: String,battle: Dictionary,index: int) -> void:
	if tag.is_empty():
		var unknown:=_cell(app,row,"?",index);unknown.tooltip_text=_loss_tooltip(app,battle,side);return
	var flag: Button=app._nation_flag(row,tag)
	flag.name=CELL_NAMES[index]
	flag.text="";flag.clip_text=true
	flag.custom_minimum_size=Vector2(COLUMNS[index],30)
	flag.add_theme_constant_override("icon_max_width",28)
	for state: String in ["normal","hover","pressed","disabled","focus"]:
		var style: StyleBox=flag.get_theme_stylebox(state).duplicate()
		style.set_content_margin_all(2)
		flag.add_theme_stylebox_override(state,style)
	flag.tooltip_text=_loss_tooltip(app,battle,side)+"\nClick: capital; Shift-right-click: diplomacy"

func _known(value: Variant) -> String:
	return "??" if value == null else str(value)
