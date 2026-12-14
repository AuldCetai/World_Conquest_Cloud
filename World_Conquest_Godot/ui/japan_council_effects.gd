extends PanelContainer
## Read-only breakdown. The native council projection is also used for settlement.
const Native = preload("res://ui/native_campaign.gd")
const Ink = preload("res://ui/title_style.gd")
const Art = preload("res://ui/japan_house_art.gd")
const GOOD := Color("#bce196")
const BAD := Color("#faab93")
const COLUMNS := {
	"income":["Income","Each point of administration above 3 adds 1.5% income at full weight."],
	"trade":["Trade","Each point of diplomacy above 3 adds 1% trade income at full weight."],
	"upkeep":["Army upkeep","Each point of military skill above 3 reduces army upkeep by 1.5% at full weight."],
	"decay":["Infamy decay","Each point of diplomacy above 3 removes an extra 0.05 infamy per month at full weight."]
}
const WEIGHTS := "Family skills range from 0 to 6. Each point below 3 reverses the effect.\nThe ruler or regent counts at 100%, the consort at 40% and an heir aged 16 or older at 20%.\nAn advisor serving as regent sets aside specialist duties."
var app: Control
var last_month := -1
var waiting := false
var content := VBoxContainer.new()

func configure(host: Control) -> void:
	app = host
	theme = Ink.make()
	custom_minimum_size.x = 888
	size_flags_horizontal = SIZE_EXPAND_FILL
	add_theme_stylebox_override("panel",Ink.plate("#0b1c19","#b99a61",1,8))
	content.add_theme_constant_override("separation",3)
	add_child(content)
	visibility_changed.connect(_schedule)
	app.day_advanced.connect(_date_changed)
	_schedule()

func _month() -> int:
	var date: Dictionary = app.state.get("date",{})
	return int(date.get("year",0))*12 + int(date.get("month",0))

func _date_changed() -> void:
	if is_visible_in_tree() and last_month != _month(): _schedule()

func _schedule() -> void:
	if waiting or not is_visible_in_tree() or app.state.is_empty(): return
	waiting = true
	app._after_day(self,_refresh)

func _clan() -> Dictionary:
	return Native.invoke("clan")

func _refresh() -> void:
	waiting = false
	if not is_visible_in_tree() or is_queued_for_deletion(): return
	last_month = _month()
	var snapshot := _clan()
	for child in content.get_children():
		content.remove_child(child)
		child.queue_free()
	var council: Dictionary = snapshot.get("council",{})
	if council.is_empty():
		Ink.label(content,snapshot.get("message","No council records available."),16)
		return
	_header(str(snapshot.get("dynasty","")))
	_summary(council.get("totals",{}))
	var members: Array = council.get("members",[])
	for i in members.size(): _member(members[i],i)
	if members.is_empty(): Ink.label(content,"There are no recorded officeholders.",14,Ink.MUTED)

func _line(parent: Control, gap: int) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",gap)
	parent.add_child(row)
	return row

func _column(parent: Control, gap: int) -> VBoxContainer:
	var result := VBoxContainer.new()
	result.add_theme_constant_override("separation",gap)
	result.size_flags_horizontal = SIZE_EXPAND_FILL
	result.size_flags_vertical = SIZE_SHRINK_CENTER
	parent.add_child(result)
	return result

func _art(parent: Control, image: Texture2D, extent: Vector2) -> TextureRect:
	var rect := TextureRect.new()
	rect.texture = image
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	rect.custom_minimum_size = extent
	rect.size_flags_vertical = SIZE_SHRINK_CENTER
	parent.add_child(rect)
	return rect

func _header(family: String) -> void:
	var row := _line(content,14)
	_art(row,Art.scene(1),Vector2(210,70)).tooltip_text = WEIGHTS
	var words := _column(row,0)
	var title := Ink.label(words,"Council influence" if family.is_empty() else "Council of House "+family,22,Ink.IVORY,true)
	title.clip_text = true
	title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	title.tooltip_text = title.text+"\n"+WEIGHTS
	var intro := Ink.label(words,"Family skills are neutral at 3. Higher skills give stronger benefits.",14,Ink.GOLD)
	intro.tooltip_text = WEIGHTS
	Ink.label(words,"Advisors grant specialist bonuses. Manage their appointments above in Council.",14,Ink.MUTED)

func _band(background: String, edge: String, pad: int) -> HBoxContainer:
	var strip := PanelContainer.new()
	var box := Ink.plate(background,edge,1,pad)
	box.content_margin_left = 8
	box.content_margin_right = 8
	strip.add_theme_stylebox_override("panel",box)
	content.add_child(strip)
	return _line(strip,6)

func _metric(parent: Control, key: String, amount: float, active: bool, summary: bool, note: String) -> void:
	var col := _column(parent,0)
	col.size_flags_horizontal = SIZE_FILL
	col.custom_minimum_size.x = 100
	var tip: String = COLUMNS[key][1] + "\n" + WEIGHTS
	if not note.is_empty(): tip = note + "\n\n" + tip
	if summary:
		var caption := Ink.label(col,COLUMNS[key][0],14,Ink.IVORY)
		caption.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		caption.tooltip_text = tip
	var tone := Ink.MUTED
	var text := "—"
	if active:
		var signed := roundi(amount*100.0)
		if signed != 0:
			tone = GOOD if (signed < 0 if key == "upkeep" else signed > 0) else BAD
		var number := String.num(signed/100.0,2).trim_suffix(".0")
		text = ("+" if signed>0 else "") + number + ("/mo" if key == "decay" else "%")
	var value := Ink.label(col,text,18 if summary else 15,tone,summary)
	value.name = key.capitalize()
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	value.tooltip_text = tip

func _summary(totals: Dictionary) -> void:
	var row := _band("#28392b","#ac9259",4)
	row.name = "Totals"
	var left := _column(row,0)
	Ink.label(left,"Current effects",18,Ink.GOLD,true)
	var hint := Ink.label(left,"Ruler or regent 100%   ·   Consort 40%   ·   Heir aged 16+ 20%",13,Ink.IVORY)
	hint.tooltip_text = WEIGHTS
	for key: String in COLUMNS:
		_metric(row,key,float(totals.get(key,0)),true,true,"")

func _member(entry: Dictionary, index: int) -> void:
	var p: Dictionary = entry.get("person",{})
	var active: bool = entry.get("active",false)
	var note: String = entry.get("note","")
	var role: String = entry.get("role","")
	var line := _band("#1b3029" if index%2 == 0 else "#142820","#354338",3)
	line.name = "Seat%d" % index
	var member := _line(line,9)
	member.size_flags_horizontal = SIZE_EXPAND_FILL
	var skills: Dictionary = p.get("skills",{})
	var stats := "ADM %d   DIP %d   MIL %d" % [skills.get("administrative",0),skills.get("diplomatic",0),skills.get("military",0)]
	var title := str(p.get("name","Vacant"))
	var tip := role + "   ·   " + title
	if not p.is_empty():
		tip += "\nAge %d   ·   %s" % [int(p.get("age",0)),stats]
		if p.get("provenance") == "generated": tip += "\nFictional character"
	if not note.is_empty(): tip += "\n"+note
	var portrait := _art(member,Art.portrait(p),Vector2(41,41))
	portrait.tooltip_text = tip
	if not active: portrait.self_modulate = Color("#a7a9a2")
	var words := _column(member,0)
	var first := _line(words,8)
	var office := Ink.label(first,role,14,Ink.GOLD if active else Ink.MUTED)
	office.tooltip_text = tip
	var person := Ink.label(first,title,15,Ink.IVORY if active else Ink.MUTED,true)
	person.size_flags_horizontal = SIZE_EXPAND_FILL
	person.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	person.clip_text = true
	person.tooltip_text = tip
	if not p.is_empty():
		Ink.label(first,stats,12,Ink.MUTED).tooltip_text = tip
	var detail := Ink.label(words,note,13,Ink.MUTED if active else Color("#d6b690"))
	detail.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	detail.tooltip_text = tip
	for key: String in COLUMNS:
		_metric(line,key,float(entry.get(key,0)),active,false,tip)
