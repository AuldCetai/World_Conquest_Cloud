extends PanelContainer
## Japan's Diplomacy tab. Opinions and quotes come from the same functions
## used by the AI and the actual agreement. No enemy troop data is requested.
const Ink = preload("res://ui/title_style.gd")
const Native = preload("res://ui/native_campaign.gd")
const GREEN := Color("#badd8b")
const RED := Color("#f39a83")
const ACTIONS := {
	"improve_relations": ["Improve Relations","An envoy improves diplomatic ties by up to 25."],
	"alliance": ["Offer Alliance","Grant mutual access and allow calls to war."],
	"end_alliance": ["Dissolve Alliance","Breaking the alliance adds 3 infamy and damages their opinion."],
	"non_aggression": ["Non-Aggression Pact","Promise peace for 365 days. Breaking the pact costs additional stability."],
	"access": ["Military Access","Mutual passage for 90 days without a duty to fight."],
}
var app: Control
var target: String
var picker: OptionButton
var content: VBoxContainer
var _last := {}
var _row_values := []
var _feedback: Label

func setup(host: Control, tag: String) -> void:
	app = host
	target = tag
	name = "ClanDiplomacy"
	theme = Ink.make()
	add_theme_stylebox_override("panel", Ink.plate("#0b1c19","#b99a61",1,10))
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation",8)
	add_child(stack)
	var bar := HBoxContainer.new()
	stack.add_child(bar)
	Ink.label(bar,"Clan relations   ",19,Ink.GOLD,true)
	picker = OptionButton.new()
	picker.name = "DiplomacyTarget"
	picker.fit_to_longest_item = false
	picker.size_flags_horizontal = SIZE_EXPAND_FILL
	picker.add_theme_font_size_override("font_size",16)
	bar.add_child(picker)
	picker.item_selected.connect(func(i: int):
		app._after_day(picker, app._diplomacy.bind(str(picker.get_item_metadata(i)))))
	content = VBoxContainer.new()
	content.add_theme_constant_override("separation",7)
	stack.add_child(content)
	_feedback = Ink.label(stack,"",15,Ink.GOLD)
	_feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_feedback.hide()
	visibility_changed.connect(func():
		if is_visible_in_tree(): app._after_day(self, refresh))
	refresh()

func _clan(tag: String) -> String:
	return str(app.map_catalog.countries.get(tag,{}).get("short_name",app.state.countries.get(tag,{}).get("name",tag)))

func _picker_rows(data: Dictionary) -> void:
	var entries: Array = data.clans
	if _row_values == entries or picker.get_popup().visible: return
	_row_values = entries
	picker.clear()
	for entry: Dictionary in entries:
		var tag := str(entry.tag)
		var opinion := "Our clan" if tag == app.state.player_tag else "Opinion %+d" % entry.opinion
		picker.add_item("%s   ·   %s%s" % [_clan(tag), opinion,"   ·   Shogun" if data.shogun == tag else ""])
		picker.set_item_metadata(picker.item_count-1,tag)
		if tag == target: picker.select(picker.item_count-1)

func _cell(parent: Control, title: String, data: Dictionary, key: String) -> void:
	var box := PanelContainer.new()
	box.name = key
	box.add_theme_stylebox_override("panel",Ink.plate("#142b25","#635539",1,8))
	box.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(box)
	var stack := VBoxContainer.new()
	stack.mouse_filter = MOUSE_FILTER_IGNORE
	box.add_child(stack)
	var head := HBoxContainer.new()
	head.mouse_filter = MOUSE_FILTER_IGNORE
	stack.add_child(head)
	var number := int(data.score)
	var ink := GREEN if number > 0 else RED if number < 0 else Ink.IVORY
	Ink.label(head,title,15,Ink.MUTED).size_flags_horizontal = SIZE_EXPAND_FILL
	Ink.label(head,"%+d  ·  %s" % [number,data.attitude],17,ink,true)
	var reasons := PackedStringArray()
	for reason: Dictionary in data.reasons:
		reasons.append("%s %+d" % [reason.label, reason.value])
	var brief := Ink.label(stack,"  ·  ".join(reasons) if reasons.size() else "No active modifiers",14)
	brief.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	box.tooltip_text = title + "   (%+d / 200)\n" % number + "\n".join(reasons)

func _choice(parent: Control, title: String, action: Callable, tip := "", reason := "") -> Button:
	# Attach deferred orders to the stable page, not a row that can be
	# replaced when a countdown advances during the background simulation.
	var b: Button = app._button(parent,title,func(): app._after_day(self,action),false)
	b.size_flags_horizontal = SIZE_EXPAND_FILL
	b.add_theme_font_size_override("font_size",15)
	b.disabled = not reason.is_empty()
	b.tooltip_text = tip if reason.is_empty() else reason+"\n"+tip
	b.clip_text = true
	b.custom_minimum_size = Vector2(192,35)
	return b

func _act(command: String, args: Dictionary) -> void:
	app._act(command,args)
	if not is_inside_tree() or is_queued_for_deletion(): return
	_feedback.text = str(app.notice.text)
	_feedback.show()

func _grid() -> GridContainer:
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation",8)
	content.add_child(grid)
	return grid

func _options(data: Dictionary) -> void:
	var grid := _grid()
	var allied: bool = app.state.player_tag in data.allies
	for action: String in ACTIONS:
		if (action=="end_alliance" and not allied) or (action=="alliance" and allied): continue
		var quote: Dictionary = data.treaties[action]
		var attempt := action in ["access","alliance","non_aggression"]
		var cost := PackedStringArray()
		if quote.gold > 0: cost.append("%.2f gold" % quote.gold)
		if quote.prestige > 0: cost.append("%.2f prestige" % quote.prestige)
		var tip := str(ACTIONS[action][1])
		if not cost.is_empty(): tip += "\nCost  " + "  ·  ".join(cost)
		var title := str(ACTIONS[action][0])
		if attempt and str(quote.reason).is_empty():
			title += "   %.0f%%" % (100.0*quote.chance)
			tip += "\nAcceptance chance %.1f%%. Prestige is spent even if declined." % (100.0*quote.chance)
		elif action == "improve_relations":
			title += "   %.2f gold" % quote.gold
		_choice(grid,title,_act.bind("treaty",{"country":target,"action":action}),tip,quote.reason).name = action
	_choice(grid,"Clan Marriage",_act.bind("royal_marriage",{"country":target}),"35 gold for ten years of ties, +20 opinion and +3 legitimacy.",data.marriage).name="ClanMarriage"
	var tip := "Requires both clans to be independent, opinion of at least +50 and at least 1.5 times their developed power."
	for kind: String in ["vassal","tributary"]:
		var title := "Offer Vassalage" if kind=="vassal" else "Offer Tributary Status"
		_choice(grid,title,_act.bind("subject",{"country":target,"kind":kind}),tip,"Requires +50 opinion." if data.their_opinion.score<50 else "")
	_choice(grid,"Prepare Declaration of War",app._open_declaration.bind(target)).add_theme_color_override("font_color",RED)

func _flags(data: Dictionary) -> void:
	for field: String in ["allies","enemies","rivals","subjects","overlord"]:
		var tags: Array = [data.overlord] if field == "overlord" and not data.overlord.is_empty() else [] if field == "overlord" else data.get(field,[])
		if tags.is_empty(): continue
		var row := HFlowContainer.new()
		content.add_child(row)
		Ink.label(row,field.capitalize()+"   ",16,Ink.MUTED).custom_minimum_size.y=32
		for entry: Variant in tags:
			app._nation_flag(row, str(entry.tag if entry is Dictionary else entry))

func refresh() -> void:
	if not is_inside_tree() or app.state.is_empty() or app._advancing: return
	var data := Native.invoke("diplomacy", {"country": target})
	if not data.get("ok",false) or not data.has("clans"): return
	if not data.clans.any(func(entry: Dictionary): return entry.tag == target):
		app._diplomacy(str(app.state.player_tag))
		return
	_picker_rows(data)
	var ours: bool = target == app.state.player_tag
	var at_war: bool = app.state.player_tag in data.enemies
	if not ours and not at_war:
		data.marriage = str(Native.invoke("marriage_options",{"country":target}).get("reason",""))
	var terms := PackedStringArray()
	if data.shogun == target: terms.append("Shogun of Japan")
	if not ours:
		if app.state.player_tag in data.allies: terms.append("Allied")
		for term: String in ["non_aggression","access","truce"]:
			var days := int(data.relation.get(term+"_until",-1))-int(app.state.day)+1
			if days>0: terms.append("%s  %d d" % [term.capitalize(),days])
		var months := int(data.relation.get("jp_ties_until",0)) - (int(app.state.date.year)-1400)*12 - int(app.state.date.month)
		if months>0: terms.append("Clan marriage  %d mo" % months)
	if at_war:
		for war: Dictionary in app.state.military.wars:
			if war.a == target or war.b == target: terms.append("At war   ·   Score %+.1f" % war.score_for_country)
	data.terms = terms
	data.erase("clans")
	if data == _last: return
	if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and not _last.is_empty():
		# Do not replace a button between mouse-down and release.
		var hovered := get_viewport().gui_get_hovered_control()
		if hovered != null and content.is_ancestor_of(hovered):
			return
	_last = data
	for child in content.get_children():
		content.remove_child(child)
		child.queue_free()
	var bar := HBoxContainer.new()
	content.add_child(bar)
	app._nation_flag(bar,target)
	var men := "??" if data.army_men == null else str(int(data.army_men))
	var figures := Ink.label(bar,"Troops %s    ·    Prestige %.1f    ·    Infamy %.1f" % [men,data.prestige,data.infamy],15)
	figures.size_flags_horizontal = SIZE_EXPAND_FILL
	figures.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	if not terms.is_empty():
		var status := Ink.label(content,"   ·   ".join(terms),16,RED if at_war else Ink.GOLD)
		status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	if ours:
		Ink.label(content,"Select another clan above to negotiate. Each score is that clan’s opinion of you.",15,Ink.MUTED).autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	else:
		var row := HBoxContainer.new()
		row.add_theme_constant_override("separation",8)
		content.add_child(row)
		_cell(row,"Their opinion of us",data.their_opinion,"TheirOpinion")
		_cell(row,"Our opinion of them",data.our_opinion,"OurOpinion")
		if at_war:
			var grid := _grid()
			_choice(grid,"Negotiate Peace",app._open_peace.bind(target))
			_choice(grid,"Offer White Peace",_act.bind("white_peace",{"country":target}))
		else: _options(data)
	_flags(data)
