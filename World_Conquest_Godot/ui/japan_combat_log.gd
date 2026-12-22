extends Control

# Daily results are grouped by side, in the same order as the deployment board.
const Style = preload("res://ui/campaign_style.gd")
const HEIGHT := 26.0
const LEAD := 190.0
const LOSS := Color("#932f25")
const MORALE := Color("#66416f")
const GAIN := Color("#346334")
const RULE := Color("#b09a70")
var _groups: Array[Dictionary] = []
var _rows: Array[Dictionary] = []
var _tips: Array[Dictionary] = []

func update_report(host: Control, data: Dictionary) -> void:
	_groups.clear()
	_rows.clear()
	_tips.clear()
	var battle: Dictionary = data.get("battle",{})
	if data.get("public_only",false) or battle.get("combat_mode","") != "japan_phases":
		hide()
		return
	var sides: Array = battle.get("sides",[])
	if sides.is_empty():
		hide()
		return
	for side: Dictionary in sides:
		if side.get("unknown",false):
			hide()
			return
		var names := PackedStringArray()
		var flag: Texture2D
		for tag: String in side.get("tags",[]):
			var nation: Dictionary = host.map_catalog.countries.get(tag,{})
			names.append(str(nation.get("short_name",tag)))
			var path := str(nation.get("flag_texture",""))
			if flag == null and not path.is_empty():
				flag = host._texture(path)
		var title := names[0] if not names.is_empty() else "Side %d" % (_groups.size()+1)
		if names.size() > 1:
			title += " +%d" % (names.size()-1)
		_groups.append({"title":title,"full":", ".join(names),"flag":flag})
	var history: Array = battle.get("history",[])
	for i in range(history.size()-1,maxi(-1,history.size()-4),-1):
		var row: Dictionary = history[i]
		var dice: Array = row.get("side_dice",[])
		# Older saves can have pre-phase history without a side roll.
		if dice.is_empty():
			continue
		var day := int(battle.get("combat_days",history.size())) - (history.size()-1-i)
		var phase := "%s %d/%d" % [row.get("round",""),int(row.get("phase_day",1)),int(battle.get("phase_length",3))]
		var cells: Array[Dictionary] = []
		var summaries: Array = row.get("side_summaries",[])
		for index in sides.size():
			var side: Dictionary = sides[index]
			var values: Dictionary = summaries[index] if index < summaries.size() else {}
			var losses := 0
			for tag: String in side.get("tags",[]):
				losses += int(row.get("losses",{}).get(tag,0))
			var die := str(int(dice[index])) if index < dice.size() else "–"
			var cell := {"lost":int(values.get("losses",losses)),"die":die,"men":"–","delta":"–","color":Style.PAPER_MUTED}
			if values.is_empty() and i == history.size()-1:
				values = side
			var tip := "%s    ·    Die %s    ·    %d lost" % [_groups[index].full,die,cell.lost]
			if values.has("men"):
				cell.men = "%d men" % int(values.men)
				tip += "    ·    %s left" % cell.men
			if values.has("morale_change"):
				var change := snappedf(float(values.morale_change)*100,0.1)
				cell.delta = "%+.1f pp" % change if not is_zero_approx(change) else "0.0 pp"
				cell.color = MORALE if change < 0 else GAIN if change > 0 else Style.PAPER_INK
				tip += "\nMorale %s" % cell.delta
				if values.has("morale"):
					tip += "    ·    %.1f%% remaining" % (float(values.morale)*100)
			cell.tip = tip
			cells.append(cell)
		_rows.append({"day":day,"phase":phase,"cells":cells})
	if _rows.is_empty():
		hide()
		return
	custom_minimum_size = Vector2(940,HEIGHT*(1+_rows.size()))
	show()
	queue_redraw()

func _get_tooltip(at: Vector2) -> String:
	for hit: Dictionary in _tips:
		if hit.rect.has_point(at):
			return hit.text
	return ""

func _text(x: float, y: float, w: float, value: String, ink: Color, px := 16, align := HORIZONTAL_ALIGNMENT_CENTER) -> void:
	value=preload("res://ui/localization.gd").text(value)
	var font := get_theme_font("font","Label") if y == 0 and px >= 16 else ThemeDB.fallback_font
	draw_string(font,Vector2(roundf(x),y+18),value,align,floorf(w),px,ink)

func _draw() -> void:
	_tips.clear()
	if _rows.is_empty():
		return
	var total := HEIGHT*(1+_rows.size())
	draw_rect(Rect2(0,0,size.x,HEIGHT),Style.NAVY)
	_text(0,0,84,"Day",Style.GOLD)
	_text(84,0,LEAD-84,"Phase",Style.GOLD)
	for i in _rows.size():
		var y := (i+1)*HEIGHT
		draw_rect(Rect2(0,y,size.x,HEIGHT),Color("#f8ecd0") if i == 0 else Color("#eadbbd") if i == 1 else Color("#f0e2c6"))
		if i == 0:
			draw_rect(Rect2(0,y,4,HEIGHT),Style.GOLD)
		_text(0,y,84,"Today" if i == 0 else str(_rows[i].day),Style.PAPER_INK)
		_text(84,y,LEAD-84,_rows[i].phase,Style.PAPER_INK)
		_tips.append({"rect":Rect2(0,y,LEAD,HEIGHT),"text":"Battle day %d    ·    %s\nEach side keeps its roll throughout the phase." % [_rows[i].day,_rows[i].phase]})
	# A fourth side and beyond share one column with individual hover details.
	var columns := mini(_groups.size(),3)
	var width := (size.x-LEAD) / columns
	for index in columns:
		var x := roundf(LEAD + index*width)
		var compact := columns == 3
		var name_width := width - (166.0 if compact else 222.0)
		var die_width := 36.0 if compact else 52.0
		var loss_width := 54.0 if compact else 76.0
		var die_x := x+name_width
		var lost_x := die_x+die_width
		var morale_x := lost_x+loss_width
		var merged := index == 2 and _groups.size() > 3
		var group: Dictionary = _groups[index]
		draw_line(Vector2(x,0),Vector2(x,total),RULE)
		var left := x+(6 if compact else 9)
		if not merged and group.flag != null:
			draw_texture_rect(group.flag,Rect2(left,7,18,12) if compact else Rect2(left,5,24,16),false)
			left += 22 if compact else 30
		var title := "%d more" % (_groups.size()-index) if merged else str(group.title)
		var px := 13 if compact else 16
		var font := ThemeDB.fallback_font if compact else get_theme_font("font","Label")
		var available := die_x-left-2
		if font.get_string_size(title,HORIZONTAL_ALIGNMENT_LEFT,-1,px).x > available:
			while title.length() > 1 and font.get_string_size(title+"…",HORIZONTAL_ALIGNMENT_LEFT,-1,px).x > available:
				title = title.left(title.length()-1)
			title += "…"
		_text(left,0,die_x-left,title,Style.INK,px,HORIZONTAL_ALIGNMENT_LEFT)
		_text(die_x,0,die_width,"Die",Style.GOLD)
		_text(lost_x,0,loss_width,"Lost" if compact else "Losses",Style.GOLD)
		_text(morale_x,0,x+width-morale_x,"Morale",Style.GOLD)
		var tip := "Other sides" if merged else str(group.full)
		tip += "\nRemaining strength, phase die, actual casualties and morale change in percentage points."
		_tips.append({"rect":Rect2(x,0,width,HEIGHT),"text":tip})
		for i in _rows.size():
			var y := (i+1)*HEIGHT
			var cells: Array = _rows[i].cells
			var cell: Dictionary = cells[index]
			var losses := int(cell.lost)
			var details := str(cell.tip)
			if merged:
				for other in range(index+1,cells.size()):
					losses += int(cells[other].lost)
					details += "\n" + str(cells[other].tip)
			_text(x+9,y,name_width-9,"Total" if merged else cell.men,Style.PAPER_INK,14 if compact else 16,HORIZONTAL_ALIGNMENT_LEFT)
			_text(die_x,y,die_width,"–" if merged else cell.die,Style.PAPER_INK)
			_text(lost_x,y,loss_width,"−%d" % losses if losses else "0",LOSS if losses else Style.PAPER_MUTED)
			_text(morale_x,y,x+width-morale_x,"–" if merged else cell.delta,Style.PAPER_MUTED if merged else cell.color,14 if compact else 16)
			_tips.append({"rect":Rect2(x,y,width,HEIGHT),"text":"Day %d    ·    %s\n%s" % [_rows[i].day,_rows[i].phase,details]})
	draw_rect(Rect2(0,0,size.x,total),RULE,false,1)
