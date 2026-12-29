extends VBoxContainer
const Native = preload("res://ui/native_campaign.gd")
const S = preload("res://ui/economy_style.gd")
const Controls = preload("res://ui/imperial_controls.gd")

var app: Control
var province: String
var dialog: AcceptDialog
var facts: Label
var progress: ProgressBar
var sides: HBoxContainer
var withdraw: Button
var armies: Array = []
var last_day := -1
var _heading: Label
var _phase: Label
var _art: TextureRect
var _percent: Label
var _fort_detail: PanelContainer
var _supply: Label
var _roll: Label
var _gain: Label
var _modifiers: Label
var _tags: Array = []
var _stalled := false
var _fortified := false
var _retreating := false
var _rules: Dictionary

func configure(host: Control, id: String, window: AcceptDialog, initial: Dictionary={}) -> void:
	app = host
	province = id
	dialog = window
	_rules = Native.read_json("res://data/content/battle_rules.json").get("siege",{})
	custom_minimum_size.x = 556
	add_theme_constant_override("separation",6)
	var header := S.panel("header")
	add_child(header)
	var top := HBoxContainer.new()
	top.add_theme_constant_override("separation",13)
	header.add_child(top)
	_art = TextureRect.new()
	_art.custom_minimum_size = Vector2(143,66)
	_art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	_art.mouse_filter = Control.MOUSE_FILTER_IGNORE
	top.add_child(_art)
	var title := VBoxContainer.new()
	title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	title.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	top.add_child(title)
	_heading = S.label("",21,S.GOLD,true)
	title.add_child(_heading)
	_phase = S.label("",16)
	_phase.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	title.add_child(_phase)
	var body := S.panel("section")
	add_child(body)
	var column := VBoxContainer.new()
	column.add_theme_constant_override("separation",8)
	body.add_child(column)
	sides = HBoxContainer.new()
	sides.add_theme_constant_override("separation",12)
	column.add_child(sides)
	facts = S.label("",17)
	facts.name = "SiegeDetails"
	facts.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	facts.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	facts.mouse_filter = Control.MOUSE_FILTER_STOP
	column.add_child(facts)
	var meter := HBoxContainer.new()
	meter.add_theme_constant_override("separation",10)
	column.add_child(meter)
	meter.add_child(S.label("Progress",16,S.GOLD))
	progress = ProgressBar.new()
	progress.name = "SiegeProgress"
	progress.show_percentage = false
	progress.custom_minimum_size.y = 14
	progress.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	progress.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	meter.add_child(progress)
	_percent = S.label("",18,S.INK,true)
	_percent.custom_minimum_size.x = 78
	_percent.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	meter.add_child(_percent)
	_fort_detail = S.panel("card")
	add_child(_fort_detail)
	var bottom := VBoxContainer.new()
	bottom.add_theme_constant_override("separation",6)
	_fort_detail.add_child(bottom)
	var metrics := HBoxContainer.new()
	bottom.add_child(metrics)
	_supply = _metric(metrics,"Fort supply","Supply falls when all friendly land routes are cut. A starving garrison suffers losses at the start of the month.")
	_roll = _metric(metrics,"Last roll  ·  D10","The most recent die roll at the end of a siege phase.")
	_gain = _metric(metrics,"Last advance","Progress gained in the last completed phase.")
	_modifiers = S.label("",15,S.GOLD)
	_modifiers.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_modifiers.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	bottom.add_child(_modifiers)
	withdraw = app._button(self,"Withdraw besieging armies",_withdraw)
	withdraw.name = "WithdrawSiege"
	withdraw.icon = preload("res://Assets/ui/army_actions/retreat.png")
	withdraw.expand_icon = true
	withdraw.add_theme_constant_override("icon_max_width",26)
	withdraw.custom_minimum_size.y = 40
	if initial.get("ok",false):
		last_day = int(app.state.get("day",0))
		_display(initial.siege)
	else:
		refresh()

func _metric(row: HBoxContainer, title: String, tip: String) -> Label:
	var column := VBoxContainer.new()
	column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	column.mouse_filter = Control.MOUSE_FILTER_STOP
	column.tooltip_text = tip
	row.add_child(column)
	var label := S.label(title,15,S.GOLD)
	label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(label)
	var value := S.label("",17)
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	column.add_child(value)
	return value

func _withdraw() -> void:
	if _retreating: return
	_retreating = true
	withdraw.disabled = true
	# Each order can refresh the entire panel. Keep the original selection.
	for key: String in armies.duplicate():
		await app._act("retreat",{"army":key})
		if not is_inside_tree() or not is_instance_valid(dialog) or dialog.is_queued_for_deletion(): return
	_retreating = false
	withdraw.disabled = false
	refresh()

func _process(_delta: float) -> void:
	if is_visible_in_tree() and int(app.state.get("day",0))!=last_day and not app._advancing:
		refresh()

func refresh() -> void:
	if is_queued_for_deletion() or not is_instance_valid(dialog) or dialog.is_queued_for_deletion(): return
	last_day = int(app.state.get("day",0))
	var response := Native.invoke("siege_report",{"province":province})
	if not response.get("ok",false):
		dialog.hide()
		dialog.queue_free()
		return
	_display(response.siege)

func _participants(attacker: String, defender: String) -> void:
	if _tags == [attacker,defender]: return
	_tags = [attacker,defender]
	for child in sides.get_children():
		sides.remove_child(child)
		child.queue_free()
	for tag: String in _tags:
		if sides.get_child_count()!=0: sides.add_child(S.icon("army",26))
		var flag: Button = app._nation_flag(sides,tag)
		flag.tooltip_text = flag.text + "\n" + flag.tooltip_text
		flag.clip_text = true
		flag.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		flag.custom_minimum_size = Vector2(160,39)
		flag.size_flags_horizontal = Control.SIZE_EXPAND_FILL

func _count(amount: Variant) -> String:
	if amount == null: return "Unknown"
	var value := str(int(amount))
	var at := value.length()-3
	while at > 0:
		value = value.insert(at,",")
		at -= 3
	return value

func _display(siege: Dictionary) -> void:
	_participants(str(siege.owner),str(siege.defender))
	var fortified := bool(siege.get("fortified",false))
	var stalled: bool = fortified and siege.get("status","")=="insufficient_manpower"
	var elapsed := int(siege.get("elapsed_days",0))
	var days := int(siege.get("phase_days",_rules.get("phase_days",7)))
	var next := int(siege.get("days_to_phase",days))
	var needed := int(siege.get("minimum_men",_rules.get("minimum_men",1000)))
	_heading.text = "Fortified siege" if fortified else "Open settlement"
	if _art.texture == null or _fortified != fortified:
		_fortified = fortified
		_art.texture = _vignette(fortified)
	var text := "Besiegers   %s        ·        Garrison   %s" % [_count(siege.get("men")),_count(siege.get("garrison"))]
	if stalled:
		_phase.text = "Day %d    ·    Siege halted" % elapsed
		text += "\nRequires %s besiegers" % _count(needed)
		if siege.get("men") != null and int(siege.men) < needed:
			text += "    ·    %s more needed" % _count(needed-int(siege.men))
	elif fortified:
		_phase.text = "Day %d    ·    Next phase in %d %s" % [elapsed,next,"day" if next==1 else "days"]
	else:
		_phase.text = "Occupation    ·    Day %d of %d" % [elapsed,_rules.get("unfortified_days",3)]
	facts.text = text
	facts.tooltip_text = "Unfortified provinces fall after uninterrupted occupation."
	if fortified:
		facts.tooltip_text = "Each phase takes %d active days and requires %s besiegers. Artillery, leadership, blockade, sabotage and the Great Wall affect progress. Attrition settles monthly." % [days,_count(needed)]
	_phase.add_theme_color_override("font_color",S.NEGATIVE if stalled else S.INK)
	progress.value = float(siege.get("progress",0))
	progress.tooltip_text = facts.tooltip_text
	if stalled != _stalled:
		_stalled = stalled
		if stalled: progress.add_theme_stylebox_override("fill",Controls.plate("#ad4b35","#ef9971"))
		else: progress.remove_theme_stylebox_override("fill")
	_percent.text = "%.1f%%" % progress.value
	_fort_detail.visible = fortified
	if fortified:
		var cut := bool(siege.get("blockaded",false))
		var supply := float(siege.get("supply",100))
		_supply.text = "%.0f%%  ·  %s" % [supply,"Blockaded" if cut else "Supplied"] if siege.has("blockaded") else "Unconfirmed"
		_supply.add_theme_color_override("font_color",S.NEGATIVE if cut else S.INK)
		var rolled: bool = siege.get("roll")!=null
		_roll.text = str(int(siege.roll)) if rolled else "—"
		_gain.text = "%+.1f%%" % float(siege.get("last_gain",0)) if rolled else "—"
		_gain.add_theme_color_override("font_color",S.POSITIVE if rolled else S.MUTED)
		var factors := PackedStringArray()
		if float(siege.get("artillery",0))>0.: factors.append("Artillery  %.1f" % float(siege.artillery))
		if float(siege.get("leadership",0))>0.: factors.append("Siege leadership  %.1f" % float(siege.leadership))
		if float(siege.get("ming_wall_reduction",0))>0.: factors.append("Great Wall  −%.1f%%" % (float(siege.ming_wall_reduction)*100.))
		_modifiers.text = "     ·     ".join(factors)
		_modifiers.visible = not factors.is_empty()
	armies = siege.get("own_armies",[])
	withdraw.visible = not armies.is_empty()
	withdraw.tooltip_text = "Order your besieging army to retreat." if armies.size()==1 else "Order all %d of your besieging armies to retreat." % armies.size()

# Two small woodcut scenes share the same hillside, lit by the setting sun.
static func _vignette(fortified: bool) -> Texture2D:
	var scene := """<defs><linearGradient id="sunset" x2="0" y2="1"><stop stop-color="#b35c43"/><stop offset="1" stop-color="#ecd994"/></linearGradient></defs>
<rect width="264" height="120" fill="url(#sunset)"/>
<circle cx="61" cy="50" r="32" fill="#ffdf91"/>
<path d="M0 50l96 -4 -49 5 64 1 -111 3M140 39l124 -6v6z" fill="#f3bd71"/>
<path d="M0 82L42 61 51 65 93 47l25 16 31 -6 28 21 55 -27 32 10v59H0Z" fill="#a16b4b"/>
<path d="M0 97l43 -17 23 6 62 -22 31 16 59 -19 46 27v32H0Z" fill="#746049"/>
<path d="M0 106l68 -13 45 4 22 -6 7 -10 69 -8 19 14 34 -3v36H0Z" fill="#393c32"/>
<path d="M0 118l17 -6 39 2 24 -7 33 4 23 -4 30 3 -60 10H0Z" fill="#e1ae66"/>"""
	if fortified:
		scene += """<path d="M92 96l5 -15 30 -1 5 -19 59 -6 5 23 37 -3 8 15 -34 -3 -48 3 -28 6z" fill="#232e2e"/>
<path d="M101 80v-9l30 -2 9 -10 56 1 4 8 26 -2v10l-40 1 -11 -7 -12 1 -9 7z" fill="#d29856"/>
<path d="M94 72l11 -7 32 -2v7zm99 -10l29 -2 12 6 -39 3z" fill="#263134"/>
<path d="M139 55V40h11V27h29v13h10v15z" fill="#ebaf64"/>
<path d="M133 26Q151 30 164 12Q178 28 192 24L181 31H148ZM124 40Q141 42 152 33H176Q187 41 202 38L191 46H137ZM113 55Q134 58 146 48H181Q196 56 214 53L197 62H131Z" fill="#192932"/>
<path d="M148 55v-9m10 9v-9m11 9v-9m10 9v-9m-19 -6v-8m10 8v-8" stroke="#432b25" stroke-width="4"/>"""
	else:
		scene += """<path d="M98 90V74h25V90M148 86V62h35V84M198 87V69h20V86" fill="#dda25b"/>
<path d="M90 76l16 -12h14l12 12M138 65l15 -16h25l16 16M191 72l13 -13h11l13 13" fill="#283135"/>
<path d="M106 91V79h7v12m46 -5V69h9v16m37 -1V73h6v10" fill="#483127"/>"""
	scene += """<path d="M0 114V88l6 -6 6 5 -6 -11 8 3 -9 -17 6 3 -8 -20 11 8 -6 -16 7 -27 9 23 7 11 -7 -3 15 22 -11 -2 12 17 -8 -1 9 17 10 -32 7 20 -4 -2 10 18 -53 15M264 120h-118l23 -14 46 -5 22 -11 15 -38 12 18" fill="#16292b"/>
<path d="M71 32q5 0 7 4 2 -4 8 -5m-6 -9q4 0 6 3 2 -4 7 -4" fill="none" stroke="#3b3631" stroke-width="2"/>
<rect x="1" y="1" width="262" height="118" fill="none" stroke="#ddae67" stroke-width="2"/>"""
	return Controls._icon("fortified" if fortified else "open_settlement",264,120,scene)
