extends PanelContainer
## Japan's Diplomacy tab. Opinions and quotes come from the same functions
## used by the AI and the actual agreement. No enemy troop data is requested.
const Ink = preload("res://ui/title_style.gd")
const Native = preload("res://ui/native_campaign.gd")
const Art = preload("res://ui/economy_style.gd")
const GREEN := Color("#badd8b")
const RED := Color("#f39a83")
const ACTIONS := {
	"improve_relations": ["Improve Relations","An envoy improves diplomatic ties by up to 25."],
	"alliance": ["Offer Alliance","Grant mutual access and allow calls to war."],
	"end_alliance": ["Dissolve Alliance","Breaking the alliance adds 3 infamy and damages their opinion."],
	"non_aggression": ["Non-Aggression Pact","Promise peace for 365 days. Breaking the pact costs additional stability."],
	"access": ["Request Military Access","Request passage through their territory for 90 days."],
	"purchase_access": ["Purchase Military Access","Offer 50 gold before inflation for 90 days of passage. Money is transferred only if accepted."],
}
var app: Control
var target: String
var picker: OptionButton
var content: VBoxContainer
var _last := {}
var _row_values := []
var _feedback: Label
var _hint: Label
var _scroll: ScrollContainer
var _revision := 0
var _province := ""
var _category := 0
var _sections: Array[Control] = []
var _toggles: Array[Button] = []
var _search: LineEdit
var _sort: OptionButton
var _home: Button
var _empty: Label
var _list: GridContainer
var _rows := {}
var _active_war := false
var _status: Label
var _capital: Button
var _figures: Label
var _relations_summary: VBoxContainer
var _relations_stamp: Array=[]
var _summary: VBoxContainer
var _names := {}
var _by_tag := {}
var _flags_cache := {}
var _terms_text := ""

func setup(host: Control, tag: String, docked := false) -> void:
	app = host
	target = tag
	for id: String in app.state.countries:
		_names[id] = str(app.map_catalog.countries.get(id,{}).get("short_name",app.state.countries[id].get("name",id)))
	name = "ClanDiplomacy"
	theme = Ink.make()
	for control in ["Button","OptionButton"]:
		for mode in ["normal","hover","pressed","disabled"]:
			theme.set_stylebox(mode,control,app.CampaignStyle.make_theme().get_stylebox(mode,control))
	add_theme_stylebox_override("panel", Ink.plate("#0c1b23","#d4aa60",1,10))
	var stack := VBoxContainer.new()
	stack.add_theme_constant_override("separation",6)
	add_child(stack)
	var bar := HBoxContainer.new()
	stack.add_child(bar)
	bar.add_theme_constant_override("separation",8)
	_home = app._button(bar,"Nations",func(): select_clan(str(app.state.player_tag)))
	_home.name = "ClanIndex"
	_home.icon = app.world_map.data.flag(app.state.player_tag)
	_home.expand_icon = true
	_home.custom_minimum_size = Vector2(102,40)
	_home.add_theme_constant_override("icon_max_width",31)
	_home.add_theme_font_size_override("font_size",15)
	_home.tooltip_text = "All nations, ranked by their opinion of us"
	picker = OptionButton.new()
	picker.name = "DiplomacyTarget"
	picker.fit_to_longest_item = false
	picker.expand_icon = true
	picker.clip_text = true
	picker.size_flags_horizontal = SIZE_EXPAND_FILL
	picker.add_theme_font_size_override("font_size",18)
	picker.add_theme_font_override("font",Ink.serif())
	picker.add_theme_constant_override("icon_max_width",32)
	picker.tooltip_text = "Switch nations here or click a province on the map."
	bar.add_child(picker)
	picker.item_selected.connect(func(i: int):
		app._after_day(self,_choose_from_list.bind(str(picker.get_item_metadata(i)))))
	if docked:
		var close: Button = app._button(bar,"×",app._close_diplomacy_dock,false)
		close.name = "CloseDiplomacy"
		close.tooltip_text = "Close diplomacy and return to the selected province."
		close.accessibility_name = "Close diplomacy"
		close.custom_minimum_size.x = 35
	_summary = VBoxContainer.new()
	_summary.add_theme_constant_override("separation",4)
	stack.add_child(_summary)
	var facts := HBoxContainer.new()
	_summary.add_child(facts)
	_capital = app._button(facts,"Capital",_focus_capital)
	_capital.icon = Art._icon_texture("market",18)
	_capital.add_theme_font_size_override("font_size",14)
	_figures = Ink.label(facts,"",14,Ink.IVORY)
	_figures.size_flags_horizontal = SIZE_EXPAND_FILL
	_figures.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_figures.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_status = Ink.label(_summary,"",14,Ink.GOLD)
	_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_relations_summary=VBoxContainer.new();_relations_summary.name="DiplomaticRelations";_summary.add_child(_relations_summary)
	_hint = Ink.label(stack,"Select a nation below or click a province on the map.",14,Ink.MUTED)
	_feedback = Ink.label(stack,"",14,Ink.GOLD)
	_feedback.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_feedback.hide()
	_feedback.visibility_changed.connect(func(): _hint.visible = not _feedback.visible and target == app.state.get("player_tag",""))
	var filters := HBoxContainer.new()
	filters.name = "RosterTools"
	stack.add_child(filters)
	_search = LineEdit.new()
	_search.placeholder_text = "Find a nation…"
	_search.clear_button_enabled = true
	_search.size_flags_horizontal = SIZE_EXPAND_FILL
	_search.add_theme_font_size_override("font_size",15)
	_search.add_theme_stylebox_override("normal",Ink.plate("#11262e","#a88a53",1,7))
	_search.add_theme_color_override("font_color",Ink.IVORY)
	_search.add_theme_color_override("font_placeholder_color",Ink.MUTED)
	_search.text_changed.connect(func(_value: String): _filter_clans())
	_search.text_submitted.connect(func(_value: String):
		for b: Button in _list.get_children():
			if b.visible:
				b.pressed.emit()
				break)
	filters.add_child(_search)
	_sort = OptionButton.new()
	_sort.add_theme_font_size_override("font_size",15)
	for label: String in ["Best opinion","Worst opinion","Name A–Z","Allies","At war"]:
		_sort.add_item(label)
	_sort.item_selected.connect(func(_index: int): _filter_clans())
	filters.add_child(_sort)
	content = VBoxContainer.new()
	content.add_theme_constant_override("separation",6)
	if docked:
		_scroll = ScrollContainer.new()
		_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		_scroll.size_flags_vertical = SIZE_EXPAND_FILL
		stack.add_child(_scroll)
		content.size_flags_horizontal = SIZE_EXPAND_FILL
		_scroll.add_child(content)
		app._layout_map_overlays.call_deferred()
	else:
		stack.add_child(content)
	visibility_changed.connect(func():
		if is_visible_in_tree(): app._after_day(self, refresh))
	refresh()

func _choose_from_list(tag: String) -> void:
	# A clan chosen from the roster can be outside explored territory.
	# Only move the map to a capital we can identify as theirs.
	if app._known_clan(app.selected_province) != tag:
		var capital := str(Native.invoke("diplomacy",{"country":tag}).get("capital",""))
		if app._known_clan(capital) == tag:
			app._choose_diplomatic_province(capital,app._campaign_generation)
			app.world_map.focus_province(capital)
			return
	select_clan(tag)

func select_clan(tag: String) -> void:
	if not is_inside_tree() or is_queued_for_deletion() or not app.state.countries.has(tag): return
	_revision += 1
	if target == app.state.player_tag and target == tag:
		_search.clear()
		_sort.select(0)
		_filter_clans()
		_search.grab_focus()
		return
	target = tag
	_last = {}
	_feedback.hide()
	if _scroll != null:
		_scroll.scroll_vertical = 0
	else:
		app._nation_panel.target = tag
		app._diplomacy_was_at_war = app._at_war_with(tag)
		app._nation_panel.bodies.Diplomacy.get_parent().scroll_vertical = 0
	if picker.get_popup().visible: picker.get_popup().hide()
	refresh()

func _clan(tag: String) -> String:
	return str(_names.get(tag,tag))

func _picker_rows(data: Dictionary) -> void:
	var entries: Array = data.clans
	if picker.get_popup().visible: return
	if _row_values != entries:
		var tags: Array = entries.map(func(item: Dictionary):return item.tag)
		if _by_tag.size()!=tags.size() or not _by_tag.has_all(tags):
			_by_tag.clear()
			picker.clear()
			tags.sort_custom(func(a: String,b: String): return _clan(a)<_clan(b))
			for tag: String in tags:
				var pos := picker.item_count
				_by_tag[tag]=pos
				picker.add_item(_clan(tag))
				picker.set_item_metadata(pos,tag)
		for entry: Dictionary in entries:
			var idx := int(_by_tag[entry.tag])
			var title := _clan(entry.tag) + ("   ·   Our nation" if entry.tag==app.state.player_tag else "   %+d" % entry.opinion)
			if picker.get_item_text(idx)!=title: picker.set_item_text(idx,title)
		_row_values = entries
	if _by_tag.has(target) and picker.selected!=_by_tag[target]: picker.select(_by_tag[target])
	# Set the button icon separately so a long drop-down never loads every flag.
	if picker.icon != _crest(target): picker.icon = _crest(target)

func _crest(tag: String) -> Texture2D:
	if not _flags_cache.has(tag): _flags_cache[tag]=app.world_map.data.flag(tag)
	return _flags_cache[tag]

func _focus_capital() -> void:
	var seat := str(_last.get("capital",""))
	if app._known_clan(seat)==target: app.world_map.focus_province(seat)

func _cell(parent: Control, title: String, data: Dictionary, key: String) -> void:
	var box := PanelContainer.new()
	box.name = key
	box.add_theme_stylebox_override("panel",Ink.plate("#152a33","#685b42",1,7))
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
	var caption := "Their view" if key=="TheirOpinion" else "Our view"
	Ink.label(head,caption,14,Ink.MUTED).size_flags_horizontal = SIZE_EXPAND_FILL
	Ink.label(head,"%+d  ·  %s" % [number,data.attitude],16,ink,true)
	var track := ColorRect.new()
	track.color = Color("#07141b")
	track.mouse_filter = MOUSE_FILTER_IGNORE
	track.custom_minimum_size.y = 5
	stack.add_child(track)
	var gauge := ColorRect.new()
	gauge.color = ink
	gauge.mouse_filter = MOUSE_FILTER_IGNORE
	track.add_child(gauge)
	var end := clampf(0.5+number/400.0,0.0,1.0)
	gauge.anchor_left = minf(.5,end)
	gauge.anchor_right = maxf(.5,end)
	gauge.anchor_bottom = 1.0
	var tick := ColorRect.new()
	tick.mouse_filter = MOUSE_FILTER_IGNORE
	tick.color = Ink.GOLD
	track.add_child(tick)
	tick.anchor_left=.5
	tick.anchor_right=.5
	tick.anchor_bottom=1.0
	tick.offset_right=1
	var reasons := PackedStringArray()
	for reason: Dictionary in data.reasons: reasons.append("%s   %+d" % [reason.label, reason.value])
	box.tooltip_text = title + "   (%+d / 200)\n" % number + "\n".join(reasons)
	box.accessibility_name = box.tooltip_text

func _choice(parent: Control, title: String, action: Callable, tip := "", reason := "") -> Button:
	# Attach deferred orders to the stable page, not a row that can be
	# replaced when a countdown advances during the background simulation.
	var b: Button = app._button(parent,title,func(): app._after_day(self,_run_choice.bind(_revision,action)),false)
	b.size_flags_horizontal = SIZE_EXPAND_FILL
	b.add_theme_font_size_override("font_size",15)
	b.disabled = not reason.is_empty()
	b.tooltip_text = tip if reason.is_empty() else reason+"\n"+tip
	b.clip_text = true
	b.custom_minimum_size = Vector2(184,34)
	b.alignment = HORIZONTAL_ALIGNMENT_LEFT
	return b

func _run_choice(revision: int, action: Callable) -> void:
	if is_visible_in_tree() and revision == _revision and action.is_valid(): action.call()

func _act(command: String, args: Dictionary) -> void:
	app._act(command,args)
	if not is_inside_tree() or is_queued_for_deletion(): return
	_feedback.text = str(app.notice.text)
	_feedback.visible = not _feedback.text.is_empty()

func _section(caption: String) -> void:
	var row := HBoxContainer.new()
	content.add_child(row)
	Ink.label(row,caption,16,Ink.GOLD,true)
	var line := ColorRect.new()
	line.color = Color("#735f3e")
	line.mouse_filter = MOUSE_FILTER_IGNORE
	line.size_flags_horizontal = SIZE_EXPAND_FILL
	line.size_flags_vertical = SIZE_SHRINK_CENTER
	line.custom_minimum_size.y = 1
	row.add_child(line)

func _grid() -> GridContainer:
	var grid := GridContainer.new()
	grid.columns = 2
	grid.add_theme_constant_override("h_separation",8)
	content.add_child(grid)
	return grid

func _switch(index: int, reset_scroll := true) -> void:
	_category = index
	for i in _sections.size():
		_toggles[i].set_pressed_no_signal(i == index)
		_sections[i].visible = i == index
	if reset_scroll and _scroll: _scroll.scroll_vertical = 0

func _tabs(at_war: bool) -> void:
	var bar := HBoxContainer.new()
	content.add_child(bar)
	var labels := ["Treaties","Influence","Hostile Actions"] if not at_war else ["Peace","Operations"]
	for i in labels.size():
		var tab: Button = app._button(bar,labels[i],_switch.bind(i),false)
		tab.name="Group"+str(i)
		tab.size_flags_horizontal = SIZE_EXPAND_FILL
		tab.toggle_mode = true
		tab.add_theme_font_size_override("font_size",15)
		tab.icon = Art._icon_texture((["diplomacy","culture","army"] if not at_war else ["scale","army"])[i],19)
		_toggles.append(tab)
		var page := VBoxContainer.new()
		page.add_theme_constant_override("separation",4)
		content.add_child(page)
		_sections.append(page)
	_switch(mini(_category,labels.size()-1),false)

func _gold(value: float) -> String:
	return ("%d" % int(value) if is_equal_approx(value,roundf(value)) else "%.2f" % value)+" gold"

func _row(page: Control, key: String, title: String, callback: Callable, details: String, cost: String, result: String, reason := "", shade := GREEN) -> Button:
	var current := page.get_node_or_null(NodePath(key)) as Button
	if current:
		current.tooltip_text = details if reason.is_empty() else reason+"\n"+details
		current.disabled = not reason.is_empty()
		current.accessibility_name = "  ".join([title,cost,reason if reason else result])
		var outcome: Label = current.get_node("Caption/Outcome")
		outcome.text = result if not reason else _why(reason)
		var colour: Color = RED if reason else shade
		if outcome.get_theme_color("font_color") != colour: outcome.add_theme_color_override("font_color",colour)
		var price_label: Label = current.get_node("Caption/Price")
		price_label.text = cost
		var gold: Color = Ink.MUTED if reason else Ink.GOLD
		if price_label.get_theme_color("font_color") != gold:
			price_label.add_theme_color_override("font_color",gold)
			current.get_node("Caption/Action").add_theme_color_override("font_color",Ink.MUTED if reason else Ink.IVORY)
		return current
	var b := _choice(page,"",callback,details,reason)
	b.name=key
	b.custom_minimum_size.y=37
	b.accessibility_name = "  ".join([title,cost,reason if reason else result])
	var line := HBoxContainer.new()
	line.name = "Caption"
	line.mouse_filter=MOUSE_FILTER_IGNORE
	b.add_child(line)
	line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	line.offset_left=13
	line.offset_right=-13
	line.add_theme_constant_override("separation",6)
	var action_name := Ink.label(line,title,15,Ink.IVORY if not reason else Ink.MUTED)
	action_name.name = "Action"
	action_name.size_flags_horizontal=SIZE_EXPAND_FILL
	action_name.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	var price := Ink.label(line,cost,14,Ink.GOLD if not reason else Ink.MUTED)
	price.name = "Price"
	price.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	var status := Ink.label(line,result if not reason else _why(reason),14,shade if not reason else RED)
	status.name = "Outcome"
	status.horizontal_alignment=HORIZONTAL_ALIGNMENT_RIGHT
	status.custom_minimum_size.x=96
	for child: Control in line.get_children(): child.mouse_filter=MOUSE_FILTER_IGNORE
	return b

func _why(reason: String) -> String:
	var lower := reason.to_lower()
	if lower.contains("18 and single"): return "No match"
	if lower.contains("different family"): return "Same family"
	if lower.contains("marriage pact"): return "Married"
	if lower.contains("nonnegative opinion"): return "Our view ≥ 0"
	if lower.contains("ceremony costs"): return "Low gold"
	for pair: Array in [["treasury","Low gold"],["insufficient gold","Low gold"],["prestige","Prestige"],["reach +50","+50 needed"],["already active","Active"],["already granted","Active"],["already assigned","On mission"],["recent refusal","Refused"],["merchant","Merchant"],["adventurer","Adventurer"],["cooldown","Cooldown"],["truce","Truce"],["claim already","Claim held"],["eligible","No match"],["independent","Not free"],["truce","Truce"]]:
		if lower.contains(pair[0]): return pair[1]
	return "Unavailable"

func _treaties(data: Dictionary, previous := {}) -> void:
	var treaties := _sections[0]
	var allied: bool = app.state.player_tag in data.allies
	for action: String in ["alliance","end_alliance","non_aggression","access","purchase_access","improve_relations"]:
		if (action=="end_alliance" and not allied) or (action=="alliance" and allied): continue
		var quote: Dictionary = data.treaties[action]
		if previous.get(action) == quote: continue
		var attempt := action in ["access","purchase_access","alliance","non_aggression"]
		var cost := PackedStringArray()
		if quote.gold > 0: cost.append(_gold(quote.gold))
		if quote.prestige > 0: cost.append("%s prestige" % str(quote.prestige))
		var tip := str(ACTIONS[action][1])
		if not cost.is_empty(): tip += "\nCost  " + "  ·  ".join(cost)
		var title := str(ACTIONS[action][0])
		var result := "+25 ties" if action=="improve_relations" else "+3 infamy"
		var shade := GREEN if action=="improve_relations" else RED
		if attempt:
			result = "%.0f%%" % (100.0*quote.chance)
			shade = GREEN if quote.chance >= 0.6 else Ink.GOLD if quote.chance >= 0.35 else RED
			if str(quote.reason).is_empty():tip += "\nAcceptance chance %.1f%%. Prestige is spent even if declined." % (100.0*quote.chance)
		_row(treaties,action,title,_act.bind("treaty",{"country":target,"action":action}),tip," + ".join(cost),result,quote.reason,shade)

func _options(data: Dictionary) -> void:
	var treaties := _sections[0]
	var influence := _sections[1]
	_treaties(data)
	_row(treaties,"PurchaseMaps","Purchase Maps",func(): preload("res://ui/map_purchase.gd").open(app,target),"Purchase a fully charted region. Sellers demand high trust and a substantial payment; strategic charts are harder to obtain.","Gold","Regions","")
	_row(treaties,"ClanMarriage","Dynastic Marriage",_act.bind("royal_marriage",{"country":target}),"Ten years of ties, +20 opinion and +3 legitimacy.","35 gold","+20 opinion",data.marriage)
	_agent(influence,data.envoy,"improve_relations",target,"Send Merchant Envoy","Send a merchant to improve relations by 20.")
	var price := "%s prestige" % str(data.subject_price)
	var tip := "Requires two independent nations, their opinion of at least +50 and 1.5 times their developed power."
	for kind: String in ["vassal","tributary"]:
		var title := "Offer Vassalage" if kind=="vassal" else "Offer Tributary Status"
		_row(influence,kind,title,_act.bind("subject",{"country":target,"kind":kind}),tip,price,"Offer",data.subject_reasons[kind])
	_info(influence,"An envoy occupies one merchant until the mission ends. A subject offer requires +50 opinion and 1.5 times their developed power.")
	var war := _choice(_sections[2],"Prepare Declaration of War",app._open_declaration.bind(target),"Review the war goal, stability cost and allies before declaring war.")
	war.name = "PrepareWar"
	war.add_theme_color_override("font_color",RED)

func _info(parent: Control, message: String) -> void:
	Ink.label(parent,message,14,Ink.MUTED).autowrap_mode = TextServer.AUTOWRAP_WORD_SMART

func _agent(page: Control, mission: Dictionary, kind: String, destination: String, caption: String, tip: String) -> void:
	var key := "Mission_" + kind
	if mission.has("id"):
		_row(page,key,caption,_act.bind("agent_task",{"action":"cancel","task":mission.id}),"Cancel this assignment. Spent gold is not returned.","%d d left" % mission.days,"Recall","",Ink.GOLD)
	else:
		tip += "\n%s   ·   %d base days. Skills shorten the mission." % [str(mission.role).capitalize(),mission.days]
		_row(page,key,caption,_act.bind("agent_task",{"type":kind,"target":destination}),tip,_gold(mission.gold),"%d d base" % mission.days,mission.reason)

func _province_options(data: Dictionary) -> void:
	var page: Control = _sections.back()
	if _province.is_empty():
		_info(page,"Click one of their provinces to manage claims and local missions.")
		return
	var place := str(app.map_catalog.provinces.get(_province,{}).get("name",_province))
	Ink.label(page,"Province   ·   " + place,16,Ink.GOLD,true)
	var claim: Dictionary = data.claim
	var reason := "" if claim.get("ok",false) else str(claim.get("message","No claim available here."))
	_row(page,"FabricateClaim","Fabricate Claim",app._choose_claim_advisor,str(claim.get("message","Choose an advisor to prepare a claim.")),_gold(claim.cost) if claim.has("cost") else "","Advisor…",reason)
	_agent(page, data.upgrade, "improve_claim", _province, "Improve Claim", "Upgrade the existing claim by one tier.")
	if data.has("fort"):
		_agent(page, data.fort, "undermine_fort", _province, "Undermine Fort", "An adventurer weakens an enemy fort for 180 days.")

func _flags(data: Dictionary) -> void:
	for field: String in ["allies","enemies","rivals","subjects","overlord"]:
		var tags: Array = [data.overlord] if field == "overlord" and not data.overlord.is_empty() else [] if field == "overlord" else data.get(field,[])
		if tags.is_empty(): continue
		var row := HFlowContainer.new()
		content.add_child(row)
		Ink.label(row,field.capitalize()+"   ",16,Ink.MUTED).custom_minimum_size.y=32
		for entry: Variant in tags:
			var tag := str(entry.tag if entry is Dictionary else entry)
			var button: Button = app._button(row,_clan(tag),_choose_from_list.bind(tag))
			button.icon = app.world_map.data.flag(tag)
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width",27)
			button.add_theme_font_size_override("font_size",15)
			button.custom_minimum_size.x = button.get_minimum_size().x + 25
			button.tooltip_text = "View diplomacy with " + _clan(tag)
			if entry is Dictionary: button.tooltip_text += "\n" + str(entry.kind).capitalize()

func _filter_clans(reset_scroll := true) -> void:
	if not is_instance_valid(_list) or not _last.has("clans"): return
	var term := _search.text.strip_edges().to_lower()
	var rows: Array = _last.clans.duplicate()
	var order := _sort.selected
	rows.sort_custom(func(a: Dictionary,b: Dictionary):
		if order==2 or a.opinion==b.opinion: return _clan(a.tag)<_clan(b.tag)
		return a.opinion < b.opinion if order==1 else a.opinion > b.opinion)
	var count := 0
	for entry: Dictionary in rows:
		var tag := str(entry.tag)
		if tag == target: continue
		var b: Button = _rows[tag]
		b.visible = (term.is_empty() or _clan(tag).to_lower().contains(term) or tag.to_lower().contains(term)) and (order!=3 or tag in _last.allies) and (order!=4 or tag in _last.enemies)
		if not b.visible: continue
		if b.get_index()!=count: _list.move_child(b,count)
		count+=1
	_empty.visible = count==0
	if reset_scroll and _scroll: _scroll.scroll_vertical=0

func _set_opinion(b: Button, tag: String, score: int) -> void:
	var title := "%s   %+d" % [_clan(tag),score]
	if b.text == title: return
	b.text = title
	if score == 0: b.remove_theme_color_override("font_color")
	else: b.add_theme_color_override("font_color",GREEN if score>0 else RED)

func _refresh_roster(data: Dictionary) -> bool:
	if not _last.has("clans") or data.clans.size()!=_last.clans.size(): return false
	var prior := _last.duplicate()
	prior.clans = data.clans
	if prior != data: return false
	for entry: Dictionary in data.clans:
		if entry.tag != target and not _rows.has(entry.tag): return false
	_last = data
	for entry: Dictionary in data.clans:
		if entry.tag != target: _set_opinion(_rows[entry.tag],entry.tag,entry.opinion)
	_filter_clans(false)
	return true

func _overview(data: Dictionary) -> void:
	_section("Nations   ·   Opinion of us")
	_list = _grid()
	_empty=Ink.label(content,"No nations match this filter.",15,Ink.MUTED)
	for entry: Dictionary in data.clans:
		var tag := str(entry.tag)
		if tag == target: continue
		var b := _choice(_list,"",_choose_from_list.bind(tag),"Open diplomacy with " + _clan(tag))
		b.icon = _crest(tag)
		b.expand_icon = true
		b.add_theme_constant_override("icon_max_width",26)
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		_set_opinion(b,tag,entry.opinion)
		_rows[tag]=b
	_filter_clans()

func _refresh_quotes(data: Dictionary) -> bool:
	# Only reuse callbacks for the same clan, province, mission id and war state.
	var prior := _last.duplicate()
	if data.has("treaties") and prior.has("treaties"): prior.treaties = data.treaties
	var clocks := []
	for key: String in ["envoy","upgrade","fort"]:
		if not data.has(key) or not data[key].has("id"): continue
		if prior.get(key,{}).get("id") != data[key].id: return false
		if prior[key].days != data[key].days:
			prior[key] = data[key]
			clocks.append(key)
	if prior != data: return false
	if data.has("treaties") and _last.treaties != data.treaties: _treaties(data,_last.treaties)
	for key: String in clocks:
		var kind: String = {"envoy":"improve_relations","upgrade":"improve_claim","fort":"undermine_fort"}[key]
		var page: Control = _sections[1] if key=="envoy" else _sections.back()
		var button: Button = page.get_node("Mission_"+kind)
		var price := "%d d left" % data[key].days
		button.get_node("Caption/Price").text = price
		button.accessibility_name = "  ".join([button.get_node("Caption/Action").text,price,"Recall"])
	_last = data
	return true

static func _access_terms(relation: Dictionary, viewer: String, other: String, today: int, state: Dictionary = {}) -> PackedStringArray:
	# Pre-v287 saves store one mutual deadline. A newer grant extends only
	# the beneficiary's right to cross, including the final day.
	var mutual := int(relation.get("access_until", -1))
	var grants = relation.get("access_grants", {})
	if not grants is Dictionary:
		grants = {}
	var ours := maxi(mutual, int(grants.get(viewer, -1))) - today + 1
	var theirs := maxi(mutual, int(grants.get(other, -1))) - today + 1
	var terms := PackedStringArray()
	if ours > 0 and ours == theirs:
		terms.append("Mutual access  "+preload("res://ui/campaign_date.gd").expires(today+ours-1,state))
	else:
		if ours > 0: terms.append("Our access  "+preload("res://ui/campaign_date.gd").expires(today+ours-1,state))
		if theirs > 0: terms.append("Their access  "+preload("res://ui/campaign_date.gd").expires(today+theirs-1,state))
	return terms

func refresh() -> void:
	if not is_inside_tree() or is_queued_for_deletion() or app.state.is_empty() or app._advancing: return
	if Input.is_mouse_button_pressed(MOUSE_BUTTON_LEFT) and not _last.is_empty():
		var hovered := get_viewport().gui_get_hovered_control()
		if hovered != null and content.is_ancestor_of(hovered): return
	var ours: bool = target == app.state.player_tag
	var place: String = app.selected_province if not ours and app._known_clan(app.selected_province)==target else ""
	var data := Native.invoke("diplomacy", {"country":target,"province":place,"with_actions":true})
	if not data.get("ok",false) or not data.has("clans") or not data.clans.any(func(entry: Dictionary):return entry.tag==target):
		if not ours: select_clan(str(app.state.player_tag))
		return
	if not ours: data.espionage = Native.invoke("actors", {"target":target})
	_relationships(data)
	_picker_rows(data)
	var at_war: bool = app.state.player_tag in data.enemies
	if _active_war != at_war:
		_category = 0
		_feedback.hide()
		_active_war = at_war
	_province = place if data.has("claim") else ""
	data.province = _province
	var terms := PackedStringArray()
	if data.shogun == target: terms.append("Shogun of Japan")
	if not ours:
		if app.state.player_tag in data.allies: terms.append("Allied")
		terms.append_array(_access_terms(data.relation, app.state.player_tag, target, int(app.state.day), app.state))
		for term: String in ["non_aggression","truce"]:
			var days := int(data.relation.get(term+"_until",-1))-int(app.state.day)+1
			if days>0: terms.append("%s  %s" % [term.capitalize(),preload("res://ui/campaign_date.gd").expires(int(data.relation.get(term+"_until",-1)),app.state)])
		var months := int(data.relation.get("jp_ties_until",0)) - (int(app.state.date.year)-1400)*12 - int(app.state.date.month)
		if months>0: terms.append("Marriage  "+preload("res://ui/campaign_date.gd").month_deadline(int(data.relation.jp_ties_until),app.state))
	if at_war:
		for war: Dictionary in app.state.military.wars:
			if war.a == target or war.b == target:
				terms.append("At war   ·   Score %+.1f" % war.score_for_country)
				data.declaration = str(war.get("declaration_id",""))
	# Ticking terms and treasury data do not invalidate focused controls.
	var summary := "   ·   ".join(terms)
	if summary!=_terms_text or _last.is_empty():
		_terms_text = summary
		_status.visible = not terms.is_empty()
		_status.text = summary
		_status.add_theme_color_override("font_color",RED if at_war else Ink.GOLD)
	var men := "Army hidden" if data.army_men == null else "Troops %d" % int(data.army_men)
	_figures.text="%s   ·   Prestige %.1f   ·   Infamy %.1f" % [men,data.prestige,data.infamy]
	var capital := str(data.capital)
	_capital.name = "Flag_" + target
	_capital.disabled = app._known_clan(capital)!=target
	_capital.tooltip_text = "The capital is unexplored." if _capital.disabled else "Centre the map on " + str(app.map_catalog.provinces.get(capital,{}).get("name",capital)) + "."
	if not ours: data.erase("clans")
	for key in ["army_men","prestige","infamy","diplomatic_standing","relation"]: data.erase(key)
	if data == _last: return
	if ours and _refresh_roster(data): return
	if not ours and not _last.is_empty() and _refresh_quotes(data): return
	_last = data
	_hint.visible = ours and not _feedback.visible
	_search.get_parent().visible = ours
	_rows.clear()
	_sections.clear()
	_toggles.clear()
	var host := content.get_parent()
	host.remove_child(content)
	for child in content.get_children():
		content.remove_child(child)
		child.queue_free()
	if ours:
		_flags(data)
		_overview(data)
		host.add_child(content)
		return
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",8)
	content.add_child(row)
	_cell(row,"Their opinion of us",data.their_opinion,"TheirOpinion")
	_cell(row,"Our opinion of them",data.our_opinion,"OurOpinion")
	_tabs(at_war)
	if at_war:
		var page := _sections[0]
		_choice(page,"Negotiate Peace",app._open_peace.bind(target),"Review demands and offers.").name="NegotiatePeace"
		_choice(page,"Offer White Peace",_act.bind("white_peace",{"country":target}),"Offer peace without demands.").name="WhitePeace"
		if not str(data.get("declaration","")).is_empty():
			_choice(page,"War Summary",app._open_war_summary.bind(data.declaration),"See participants and war score.").name="WarSummary"
	else:
		_options(data)
		_info(_sections[0],"Percentages show acceptance chances. Hover for conditions and effects.")
	_province_options(data)
	_espionage()
	_flags(data)
	host.add_child(content)

func _espionage() -> void:
	if _sections.is_empty(): return
	var page: Control = _sections.back()
	var intelligence: Dictionary = _last.get("espionage", {})
	if intelligence.is_empty(): intelligence=Native.invoke("actors", {"target":target})
	for kind: String in ["build_spy_network", "steal_technology", "assassinate_ruler"]:
		var spec: Dictionary = intelligence.get("options", {}).get(kind, {})
		var task := ""
		for id: String in intelligence.get("tasks", {}):
			var job: Dictionary = intelligence.tasks[id]
			if job.type == kind and job.target == target: task = id
		if not task.is_empty():
			_choice(page, "Recall " + str(spec.get("name", kind)) + (" (%.1f / 100)" % float(intelligence.get("spy_network",0)) if kind=="build_spy_network" else ""), _act.bind("agent_task", {"action":"cancel", "task":task}), "Release the assigned agent.")
		else:
			var tip := str(spec.get("description", ""))
			if kind == "steal_technology": tip = "Requires 25 network; consumes 20. Recover research knowledge from a more advanced country. Can fail."
			if kind == "assassinate_ruler": tip = "Requires 60 network; consumes 50. Failure costs 20 prestige, +12 Infamy in total and up to -100 diplomatic ties."
			_choice(page, str(spec.get("name", kind)) + (" (%.1f / 100)" % float(intelligence.get("spy_network",0)) if kind=="build_spy_network" else ""), _act.bind("agent_task", {"type":kind, "target":target}), tip, ("No available " + app._agent_role_name("adventurer") + ".") if int(intelligence.get("summary",{}).get("adventurer",{}).get("available",0))<=0 else str(spec.get("reason", "")))

func _relationships(data: Dictionary) -> void:
	var stamp: Array=[target,data.get("ruler",""),data.get("ruler_name",""),data.get("allies",[]),data.get("subjects",[]),data.get("overlord",""),data.get("enemies",[])]
	if stamp==_relations_stamp:return
	_relations_stamp=stamp.duplicate(true)
	for child in _relations_summary.get_children():_relations_summary.remove_child(child);child.queue_free()
	var ruler: Button=app._button(_relations_summary,"Ruler: "+str(data.get("ruler_name","Unknown")),func():preload("res://ui/character_card.gd").open(app,str(data.get("ruler",""))))
	ruler.name="DiplomacyRuler";ruler.alignment=HORIZONTAL_ALIGNMENT_LEFT
	preload("res://ui/character_card.gd").bind_person(ruler,app,str(data.get("ruler","")))
	for kind: String in ["allies","subjects","overlord","enemies"]:
		var tags: Array=[]
		if kind=="overlord":
			if not str(data.get(kind,"")).is_empty():tags.append(str(data[kind]))
		else:
			for entry in data.get(kind,[]):tags.append(str(entry.get("tag","")) if entry is Dictionary else str(entry))
		var row:=HFlowContainer.new();row.name=kind.capitalize();_relations_summary.add_child(row)
		Ink.label(row,"At war:" if kind=="enemies" else kind.capitalize()+":",14,Ink.IVORY)
		if tags.is_empty():Ink.label(row,"None",14,Ink.MUTED)
		for tag: String in tags:
			var flag: Button=app._button(row,"",func():select_clan(tag))
			flag.icon=app.world_map.data.flag(tag);flag.expand_icon=true;flag.custom_minimum_size=Vector2(34,24);flag.add_theme_constant_override("icon_max_width",28)
			flag.tooltip_text=_clan(tag)
