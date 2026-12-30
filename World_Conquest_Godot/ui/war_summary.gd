extends VBoxContainer
const S = preload("res://ui/economy_style.gd")
const Controls = preload("res://ui/imperial_controls.gd")
const Orders = preload("res://ui/field_orders.gd")
const Native = preload("res://ui/native_campaign.gd")
const METRICS := ["men", "manpower", "casualties", "war_exhaustion"]
const TITLES := ["Army", "Manpower", "Casualties", "Exhaustion"]

func _men(value: int) -> String:
	var result := str(value)
	var at := result.length()-3
	while at > 0:
		result = result.insert(at,",")
		at -= 3
	return result

func configure(app: Control, report: Dictionary) -> void:
	custom_minimum_size.x = 746
	add_theme_constant_override("separation", 6)
	var declaration: Dictionary = report.get("declaration", {})
	_overview(app, declaration)
	for side: String in ["attackers", "defenders"]:
		if not declaration.get(side, []).is_empty(): _participants(app, report, side)
	var battles: Array = report.get("battle_history",[]).duplicate()
	var bar := S.panel("field")
	add_child(bar)
	var history := HBoxContainer.new()
	bar.add_child(history)
	history.add_child(S.icon("army",22))
	var title := S.label("Battle history    ·    %d" % battles.size(),18,S.GOLD,true)
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	history.add_child(title)
	if battles.is_empty():
		history.add_child(S.label("No completed battles",15,S.MUTED))
		return
	history.add_child(S.label("Attacker victory",15,Color("#6fd18a")))
	history.add_child(S.label("   /   ",15,S.MUTED))
	history.add_child(S.label("Defender victory",15,Color("#f2796e")))
	var header:=_row("BattleHistoryHeader")
	for index in COLUMNS.size():_cell(app,header,["Province","Days","Att.","Losses","·","Losses","Def.","Warscore"][index],index)
	battles.sort_custom(func(a: Dictionary,b: Dictionary):return int(a.get("end_day",0))>int(b.get("end_day",0)))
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
		var attackers:=_cell(app,row,_men(int(battle.get("attacker_losses",0))),3)
		attackers.tooltip_text=_loss_tooltip(app,battle,"attacker")
		_cell(app,row,"·",4)
		var defenders:=_cell(app,row,_men(int(battle.get("defender_losses",0))),5)
		defenders.tooltip_text=_loss_tooltip(app,battle,"defender")
		_flag(app,row,_lead_tag(battle,declaration,"defender"),"defender",battle,6)
		var score:=_cell(app,row,"%+.2f" % battle.get("warscore_change",0),7)
		score.add_theme_color_override("font_color",Color("#c8af79") if battle.get("inconclusive",false) else Color("#6fd18a") if battle.get("attacker_won",false) else Color("#f2796e"))
		score.tooltip_text="Inconclusive" if battle.get("inconclusive",false) else "Attacker victory" if battle.get("attacker_won",false) else "Defender victory"
		score.tooltip_text+="\nActual battle-score change, from the battle attacker's perspective."

func _overview(app: Control, declaration: Dictionary) -> void:
	var header := S.panel("header")
	add_child(header)
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 13)
	header.add_child(row)
	var art := Orders._painting(app)
	if art != null:
		var photo := TextureRect.new()
		photo.texture = art
		photo.custom_minimum_size = Vector2(151,70)
		photo.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		photo.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		photo.mouse_filter = Control.MOUSE_FILTER_IGNORE
		row.add_child(photo)
	var text := VBoxContainer.new()
	text.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	text.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	text.add_theme_constant_override("separation",3)
	row.add_child(text)
	var cb := str(declaration.get("cb",""))
	var rule: Dictionary = Native.read_json("res://data/content/casus_belli.json").get("types",{}).get(cb,{})
	var title := str(rule.get("name",cb.capitalize())) if not cb.is_empty() else "War report"
	var cause := S.label(title,21,S.GOLD,true)
	cause.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	cause.mouse_filter = Control.MOUSE_FILTER_STOP
	cause.tooltip_text = str(rule.get("description","Casus belli"))
	text.add_child(cause)
	var goal: Array = declaration.get("goal",[]) if declaration.get("goal") is Array else []
	if not goal.is_empty():
		var label := str(goal[0]).capitalize()
		if goal.size()>1 and goal[1]!=null:
			label += "  ·  " + str(app.map_catalog.provinces.get(goal[1],{}).get("name",goal[1]))
		var objective := S.label("War goal    " + label,16)
		objective.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
		text.add_child(objective)
		if goal.size()>1 and goal[1]!=null:
			objective.mouse_filter=Control.MOUSE_FILTER_STOP
			objective.mouse_default_cursor_shape=Control.CURSOR_POINTING_HAND
			objective.tooltip_text="Click to centre on the war goal."
			objective.gui_input.connect(func(event: InputEvent):
				if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_LEFT:app.world_map.focus_province(str(goal[1])))
	var id := str(declaration.get("id",""))
	if id.is_empty(): return
	for war: Dictionary in app.state.get("war_banners",[]):
		if str(war.get("id",""))!=id or war.get("score")==null: continue
		var amount := float(war.score)
		var score := VBoxContainer.new()
		score.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		row.add_child(score)
		score.add_child(S.label("Your warscore",15,S.GOLD))
		var value := S.label("%+.1f%%" % amount,23,S.POSITIVE if amount>0. else S.NEGATIVE if amount<0. else S.INK,true)
		value.name = "CurrentWarscore"
		value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		score.add_child(value)
		break
	# Reports can be large. Refresh on request instead of issuing a full
	# history query on every simulation day while this window is open.
	var refresh: Button = app._button(row,"Refresh",_refresh_report.bind(app,id))
	refresh.name = "RefreshWarReport"
	refresh.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	refresh.tooltip_text = "Update the participants, casualties and completed battles."

func _refresh_report(app: Control, id: String) -> void:
	var report := Native.invoke("war_report", {"declaration":id})
	if not report.get("ok",false):
		var control := find_child("RefreshWarReport",true,false) as Button
		if control:
			control.disabled = true
			control.text = "War ended"
			control.tooltip_text = str(report.get("message","No further reports are available."))
		return
	for child in get_children():
		remove_child(child)
		child.queue_free()
	configure(app,report)

func _participants(app: Control, report: Dictionary, side: String) -> void:
	var entries: Array = report.declaration[side]
	var panel := S.panel("section")
	add_child(panel)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation", 3)
	panel.add_child(column)
	var heading := HBoxContainer.new()
	heading.add_theme_constant_override("separation",6)
	column.add_child(heading)
	var team := S.label("%s    ·    %d" % [side.capitalize(), entries.size()],17,S.GOLD,true)
	team.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	heading.add_child(team)
	for label in TITLES: _stat(heading,label, S.GOLD,15)
	for tag: String in entries:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation",6)
		column.add_child(row)
		var flag: Button = app._nation_flag(row,tag)
		flag.tooltip_text = flag.text + "\n" + flag.tooltip_text
		flag.clip_text = true
		flag.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		flag.custom_minimum_size = Vector2(176,34)
		flag.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		flag.alignment = HORIZONTAL_ALIGNMENT_LEFT
		flag.add_theme_font_size_override("font_size",16)
		var info: Dictionary = report.get("participants", {}).get(tag, {})
		for key in METRICS:
			var value = info.get(key)
			var number := "—" if value == null else "%.2f" % float(value) if key=="war_exhaustion" else _men(int(value))
			var label := _stat(row,number,S.MUTED if value == null else S.INK)
			label.name = key.to_pascal_case()
			label.mouse_filter = Control.MOUSE_FILTER_STOP
			label.tooltip_text = "No intelligence available." if value==null else TITLES[METRICS.find(key)]+"  "+number

func _stat(row: Container, text: String, color: Color, pixels := 17) -> Label:
	var label := S.label(text,pixels,color)
	label.custom_minimum_size.x = 112
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(label)
	return label

const COLUMNS: Array[int]=[180,53,48,90,12,90,48,100]
const CELL_NAMES: Array[String]=["Province","Duration","AttackerFlag","AttackerLosses","LossSeparator","DefenderLosses","DefenderFlag","Warscore"]
func _row(key: String) -> HBoxContainer:
	var row:=HBoxContainer.new();row.name=key
	row.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	row.add_theme_constant_override("separation",11)
	var head := key=="BattleHistoryHeader"
	var tint := "#26353a" if head else "#17272e" if get_child_count()%2==0 else "#1b3038"
	var style := Controls.plate(tint,"#6d6249" if head else "#35484d")
	row.draw.connect(func(): row.draw_style_box(style,Rect2(Vector2.ZERO,row.size)))
	row.custom_minimum_size.y = 27 if head else 33
	add_child(row)
	return row
func _cell(app: Control,row: HBoxContainer,value: String,index: int) -> Label:
	var label: Label=app._label(row,value)
	var head := row.name=="BattleHistoryHeader"
	label.add_theme_font_size_override("font_size",15 if head else 16)
	label.add_theme_color_override("font_color",S.GOLD if head else S.INK)
	if index==0 or index==7:
		var pad := StyleBoxEmpty.new()
		pad.set_content_margin(SIDE_LEFT if index==0 else SIDE_RIGHT,9.)
		label.add_theme_stylebox_override("normal",pad)
	label.name=CELL_NAMES[index]
	label.custom_minimum_size.x=COLUMNS[index]
	label.clip_text=true
	label.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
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
