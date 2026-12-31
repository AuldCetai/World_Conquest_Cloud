extends PanelContainer
## Shared technology presentation for every nation in the expanded campaign. The simulation owns progress, eligibility and all rolls.
const Native = preload("res://ui/native_campaign.gd")
const S = preload("res://ui/economy_style.gd")
const Art = preload("res://ui/japan_technology_art.gd")
const BRANCHES := ["military", "agriculture", "industry", "economy", "administration"]
const SYMBOLS := ["army", "wheat", "anvil", "income", "culture"]
const SPONSORS := {"court":["State Sponsorship","economy","administration"],
	"temple":["Religious Schools","agriculture","industry"],"clan":["Military Patronage","military"]}
const EFFECTS := {"agriculture_output_pct":"Agricultural output","army_attack_pct":"Army attack",
	"center_combat_width":"Center combat width","army_defense_pct":"Army defense","army_morale_pct":"Army morale","army_upkeep_pct":"Army upkeep",
	"building_cost_pct":"Construction cost","building_speed_pct":"Construction speed",
	"farm_build_cost_pct":"Farm construction cost","firearm_attack_pct":"Firearm attack",
	"food_storage_capacity_pct":"Food storage capacity","industry_output_pct":"Industrial output",
	"iron_output_pct":"Iron output","recruitment_cost_pct":"Recruitment cost","research_speed_pct":"Research speed",
	"silver_output_pct":"Silver output","stability_points":"Stability","supply_capacity_pct":"Supply capacity",
	"tax_income_pct":"Tax income","trade_income_pct":"Trade income","unlock_matchlock_units":"Matchlock units",
	"unrest_points":"Local unrest"}

var building_catalog:Dictionary={}
var app: Control
var selected := ""
var country := ""
var sponsor := "court"
var info: Dictionary
var entries := {}
var cards := {}
var sponsor_buttons := {}

var picker: OptionButton
var badge: TextureRect
var count_label: Label
var bar: ProgressBar
var current: Button
var branches: HBoxContainer
var lists: ScrollContainer
var possibilities: OptionButton
var innovations: VBoxContainer
var details: VBoxContainer
var detail_scroll: ScrollContainer
var heading: Label
var points: Label
var art: TextureRect
var action: Button
var estimate: Label
var last_month := ""
var pending := false

func configure(host: Control) -> void:
	app = host
	var building_rules:=Native.read_json("res://data/content/trade_type_1.json")
	building_catalog=building_rules.get("buildings",{}).duplicate(true)
	for key:String in building_rules.get("japan_buildings",{}):
		var entry:Dictionary=building_catalog.get(key,{}).duplicate(true)
		entry.merge(building_rules.japan_buildings[key],true);building_catalog[key]=entry
	name = "JapanTechnology"
	country = app.state.player_tag
	theme = S.make_theme()
	size_flags_vertical = SIZE_EXPAND_FILL
	add_theme_stylebox_override("panel",_skin("frame",9))
	var layout := _column(self,6)
	_top(layout)
	_board(layout)
	_footer(layout)
	app.day_advanced.connect(_month_changed)
	visibility_changed.connect(_on_visible)
	_reload(true)

func _skin(type: String, pad: int) -> StyleBoxTexture:
	var box := S._plate(type).duplicate() as StyleBoxTexture
	box.set_content_margin_all(pad)
	return box

func _row(parent: Control, gap := 6) -> HBoxContainer:
	var node := HBoxContainer.new()
	node.add_theme_constant_override("separation",gap)
	parent.add_child(node)
	return node

func _column(parent: Control, gap := 4) -> VBoxContainer:
	var node := VBoxContainer.new()
	node.add_theme_constant_override("separation",gap)
	parent.add_child(node)
	return node

func _panel(parent: Control, kind := "field", pad := 6) -> PanelContainer:
	var panel := PanelContainer.new()
	panel.add_theme_stylebox_override("panel",_skin(kind,pad))
	parent.add_child(panel)
	return panel

func _text(parent: Control, value: String, px := 14, color := S.INK, bold := false) -> Label:
	var label := S.label(value,px,color,bold)
	parent.add_child(label)
	return label

func _flex(node: Control, weight := 1.) -> void:
	node.size_flags_horizontal = SIZE_EXPAND_FILL
	node.size_flags_stretch_ratio = weight

func _options(parent: Control, id: String) -> OptionButton:
	var options := OptionButton.new()
	options.name = id
	options.fit_to_longest_item = false
	options.clip_text = true
	options.add_theme_font_size_override("font_size",15)
	options.get_popup().add_theme_font_size_override("font_size",15)
	options.get_popup().max_size.y = 410
	for style: String in ["normal","hover","pressed"]:
		options.add_theme_stylebox_override(style,_skin("button" if style=="normal" else "button_"+style,7))
	parent.add_child(options)
	return options

func _top(layout: VBoxContainer) -> void:
	var line := _row(_panel(layout,"header",8),10)
	_text(line,"Country",15)
	badge = TextureRect.new()
	badge.custom_minimum_size = Vector2(36,24)
	badge.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	badge.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	line.add_child(badge)
	picker = _options(line,"ResearchCountry")
	_flex(picker,1.05)
	for tag: String in app.state.countries:
		if tag == "Neutral" or not app.map_catalog.countries.has(tag): continue
		var clan_name: String = app.map_catalog.countries[tag].get("short_name",tag)
		picker.add_item(clan_name + (" (you)" if tag == app.state.player_tag else ""))
		picker.set_item_metadata(picker.item_count-1,tag)
		if tag == country: picker.select(picker.item_count-1)
	picker.item_selected.connect(func(index: int):
		country = picker.get_item_metadata(index)
		app._after_day(self,_reload.bind(true)))
	picker.tooltip_text = "Compare national knowledge. Only your own country can issue research orders."
	var title := _text(line,"Technology",25,S.INK,true)
	title.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_flex(title,.9)
	count_label = _text(line,"0 / 40",15,S.GOLD)
	count_label.mouse_filter = MOUSE_FILTER_STOP
	_text(line,"Current research",15)
	current = Button.new()
	current.name = "CurrentResearch"
	current.clip_text = true
	current.add_theme_font_size_override("font_size",14)
	current.add_theme_stylebox_override("normal",_skin("field",7))
	current.pressed.connect(func():
		if entries.has(info.get("active","")): _select(info.active,true))
	line.add_child(current)
	_flex(current,1.3)
	bar = ProgressBar.new()
	bar.custom_minimum_size = Vector2(115,24)
	bar.size_flags_vertical = SIZE_SHRINK_CENTER
	bar.add_theme_stylebox_override("background",_skin("field",3))
	bar.add_theme_stylebox_override("fill",S._rail(Color("#658c37"),Color("#abc56b"),3))
	bar.add_theme_color_override("font_color",S.INK)
	bar.add_theme_color_override("font_outline_color",Color.BLACK)
	bar.add_theme_constant_override("outline_size",3)
	bar.add_theme_font_size_override("font_size",14)
	line.add_child(bar)

func _board(layout: VBoxContainer) -> void:
	var board := _panel(layout,"field",6)
	board.size_flags_vertical = SIZE_EXPAND_FILL
	board.size_flags_stretch_ratio = 1.87
	var stack := _column(board,4)
	var row := _row(stack,5)
	for i in BRANCHES.size():
		var tab := Button.new()
		tab.icon = Art.symbol(SYMBOLS[i],25)
		tab.name = BRANCHES[i].capitalize()
		tab.text = tab.name
		tab.add_theme_font_size_override("font_size",17)
		tab.add_theme_font_override("font",S._font(true))
		tab.add_theme_stylebox_override("normal",_skin("header",6))
		tab.tooltip_text = "Select the next available %s technology." % BRANCHES[i]
		tab.pressed.connect(_focus_branch.bind(BRANCHES[i]))
		row.add_child(tab)
		_flex(tab)

	lists = ScrollContainer.new()
	lists.name = "ResearchScroll"
	lists.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	lists.size_flags_vertical = SIZE_EXPAND_FILL
	lists.follow_focus = true
	stack.add_child(lists)
	branches = _row(lists,5)
	_flex(branches)
	branches.size_flags_vertical = SIZE_EXPAND_FILL
	lists.resized.connect(_fit_rows)
	lists.get_v_scroll_bar().visibility_changed.connect(_fit_rows)

func _footer(layout: VBoxContainer) -> void:
	var row := _row(layout,6)
	row.custom_minimum_size.y = 212
	row.size_flags_vertical = SIZE_EXPAND_FILL
	var left := _panel(row,"field",6)
	_flex(left,.29)
	var stack := _column(left,4)
	possibilities = _options(stack,"InnovationFilter")
	for title in ["Possible Innovations","All Innovations","Discovered Innovations"]:
		possibilities.add_item(title)
	possibilities.item_selected.connect(func(_i: int): _list_innovations())
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.size_flags_vertical = SIZE_EXPAND_FILL
	stack.add_child(scroll)
	innovations = _column(scroll,1)
	_flex(innovations)
	var right := _panel(row,"field",6)
	_flex(right,.71)
	var content := _column(right,4)
	var top := _row(_panel(content,"header",7),7)
	heading = _text(top,"",17,S.INK,true)
	heading.clip_text = true
	heading.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	heading.mouse_filter = MOUSE_FILTER_STOP
	_flex(heading)
	top.add_child(S.icon("culture",20))
	points = _text(top,"",14,S.GOLD,true)
	points.mouse_filter = MOUSE_FILTER_STOP
	var panel := _row(content,10)
	panel.size_flags_vertical = SIZE_EXPAND_FILL
	art = TextureRect.new()
	art.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	art.clip_contents = true
	art.mouse_filter = MOUSE_FILTER_STOP
	panel.add_child(art)
	_flex(art,.25)
	detail_scroll = ScrollContainer.new()
	detail_scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	panel.add_child(detail_scroll)
	_flex(detail_scroll,.47)
	details = _column(detail_scroll,4)
	_flex(details)
	var orders := _column(panel,2)
	_flex(orders,.28)
	var group := ButtonGroup.new()
	for id: String in SPONSORS:
		var b := Button.new()
		b.name = id.capitalize()
		b.toggle_mode = true
		b.button_group = group
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.add_theme_font_size_override("font_size",14)
		b.custom_minimum_size.y = 25
		b.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
		b.add_theme_stylebox_override("hover",_skin("button_hover",3))
		b.add_theme_stylebox_override("pressed",_skin("header",3))
		b.add_theme_stylebox_override("disabled",StyleBoxEmpty.new())
		b.tooltip_text = "+10% research speed for " + " and ".join(SPONSORS[id].slice(1)) + "."
		b.pressed.connect(func():
			sponsor = id
			_update_order())
		sponsor_buttons[id] = b
		orders.add_child(b)
	estimate = _text(orders,"",13,S.GOLD)
	estimate.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	estimate.size_flags_vertical = SIZE_EXPAND_FILL
	estimate.clip_text = true
	action = Button.new()
	action.name = "StartResearch"
	action.custom_minimum_size.y = 36
	action.add_theme_font_size_override("font_size",15)
	action.add_theme_font_override("font",S._font(true))
	action.add_theme_stylebox_override("normal",_skin("gold",5))
	action.add_theme_stylebox_override("hover",_skin("gold_hover",5))
	action.add_theme_stylebox_override("disabled",_skin("disabled",5))
	action.add_theme_color_override("font_color",Color("#241b14"))
	action.add_theme_color_override("font_hover_color",Color("#241b14"))
	action.add_theme_color_override("font_disabled_color",S.MUTED)
	action.pressed.connect(_start)
	orders.add_child(action)

func _month_changed() -> void:
	if not is_visible_in_tree() or app.state.is_empty(): return
	if _period() != last_month: app._after_day(self,_reload)

func _on_visible() -> void:
	if is_visible_in_tree() and not app.state.is_empty(): app._after_day(self,_reload)

func _period() -> String:
	# Results settle on the final day. Neighbour knowledge refreshes on
	# the first day of the next month, so these are separate update points.
	var date: Dictionary = app.state.date
	var year := int(date.year)
	var leap := year%4 == 0 and (year%100 != 0 or year%400 == 0)
	var days := [31,29 if leap else 28,31,30,31,30,31,31,30,31,30,31]
	return "%d-%d-%d" % [year,date.month,int(date.day == days[int(date.month)-1])]

func _reload(reset := false) -> void:
	var result := Native.invoke("japan_research",{"tag":country})
	if not result.get("ok",false):
		action.disabled = true
		estimate.text = result.get("message","Research unavailable")
		return
	if selected.is_empty() or reset: sponsor = result.get("sponsor","court")
	if sponsor not in SPONSORS: sponsor = "court"
	_apply(result,reset)

func _apply(result: Dictionary, reset := false) -> void:
	info = result
	last_month = _period()
	if entries.is_empty():
		for entry: Dictionary in info.entries: entries[entry.id] = entry
		_create_cards()
	if entries.is_empty(): return
	if reset or selected.is_empty():
		selected = info.active if entries.has(info.active) else _next("military")
		possibilities.select(0)
	badge.texture = app.world_map.data.flag(country)
	var total := 0
	for id: String in cards:
		if id in info.known: total += 1
	count_label.text = "%d / %d" % [total,cards.size()]
	count_label.tooltip_text = "%d technologies and %d innovations discovered." % [total,info.known.size()-total]
	if entries.has(info.active):
		var tech: Dictionary = entries[info.active]
		var invested := float(info.progress.get(info.active,0))
		current.text = tech.name_en
		current.tooltip_text = "%s\n%d / %d points invested. Click to inspect." % [tech.name_en,invested,tech.research_cost_points]
		bar.value = 100.*invested/float(tech.research_cost_points)
	else:
		current.text = "No active research"
		current.tooltip_text = "Research points are banked until you choose a technology."
		bar.value = 0
	bar.tooltip_text = current.tooltip_text
	points.text = "Research points  %d   (+%.1f/mo)" % [info.points,info.monthly_points]
	points.tooltip_text = ("Monthly base  %.1f\nNobility  %+.1f%%  (power × loyalty / 120, up to 25%%)\nActive Academy levels  %d   %+.1f%%  (up to 50%%)\nSchools, libraries and printing  +%d RP (up to 30)\nTechnology  %+.1f%%\nCurrent sponsor  %+.1f%%\nMonthly total  %.2f\nUnspent points are banked." %
		[info.monthly_base,info.nobility_pct,info.academy_levels,info.academy_pct,info.get("school_points",0),info.technology_pct,info.sponsor_pct,info.monthly_points])
	for id: String in cards: _card_design(id,entries[id])
	_select(selected,reset,true)

func _clear(parent: Node) -> void:
	for child: Node in parent.get_children():
		parent.remove_child(child)
		child.queue_free()

func _create_cards() -> void:
	for branch: String in BRANCHES:
		var col := _column(branches,7)
		var previous := ""
		_flex(col)
		col.size_flags_vertical = SIZE_EXPAND_FILL
		for e: Dictionary in entries.values():
			if e.category != branch or e.type != "technology": continue
			var b := Button.new()
			b.name = e.id
			b.clip_text = true
			b.size_flags_vertical = SIZE_EXPAND_FILL
			b.mouse_default_cursor_shape = CURSOR_POINTING_HAND
			b.add_theme_stylebox_override("hover",_skin("button_hover",4))
			b.add_theme_stylebox_override("pressed",_skin("button_pressed",4))
			b.add_theme_stylebox_override("focus",StyleBoxEmpty.new())
			b.pressed.connect(_select.bind(e.id,false))
			col.add_child(b)
			var label := _text(b,e.name_en,15)
			label.name = "Title"
			label.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			label.set_anchors_and_offsets_preset(PRESET_FULL_RECT,PRESET_MODE_MINSIZE,4)
			label.offset_top = 0
			label.offset_bottom = 0
			label.max_lines_visible = 2
			label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
			cards[e.id] = b
			b.mouse_entered.connect(_highlight.bind(b))
			b.mouse_exited.connect(_restore.bind(b))
			# Vertical arrows only connect consecutive prerequisites.
			# Other parents light up on the board and in the detail.
			if previous in e.prerequisites_all:
				var pointer := Control.new()
				pointer.mouse_filter = MOUSE_FILTER_IGNORE
				b.add_child(pointer)
				pointer.set_anchors_and_offsets_preset(PRESET_CENTER_TOP)
				pointer.offset_top = -7
				pointer.draw.connect(_arrow.bind(pointer))
			previous = e.id
	_fit_rows.call_deferred()

func _fit_rows() -> void:
	if not is_instance_valid(lists): return
	var px := clampi(int((lists.size.y-49)/8./2.7),13,17)
	for b: Button in cards.values():
		b.custom_minimum_size.y = 2*px + 8
		b.get_node("Title").add_theme_font_size_override("font_size",px)

func _arrow(pointer: Control) -> void:
	pointer.draw_colored_polygon(PackedVector2Array([Vector2(-6,0),Vector2(6,0),Vector2(0,7)]),Color("#8d581e"))
	pointer.draw_colored_polygon(PackedVector2Array([Vector2(-5,0),Vector2(5,0),Vector2(0,5)]),Color("#f7d17c"))

func _requirements(entry: Dictionary) -> Array:
	var required: Array = entry.prerequisites_all.duplicate()
	if not entry.parent_technology_id.is_empty() and not entry.parent_technology_id in required:
		required.append(entry.parent_technology_id)
	return required

func _eligible(entry: Dictionary) -> bool:
	if not info.get("alive",true) or info.year < entry.available_from_year or entry.id in info.known: return false
	for id: String in _requirements(entry):
		if not id in info.known: return false
	return true

func _chance(entry: Dictionary) -> float:
	if not _eligible(entry): return 0.
	if entry.type == "technology":
		return entry.technology_diffusion_monthly_chance_pct if entry.id in info.neighbors_known else 0.
	return entry.innovation_monthly_chance_pct + (entry.neighbor_innovation_bonus_pp if entry.id in info.neighbors_known else 0.)

func _next(branch: String) -> String:
	var first := ""
	for e: Dictionary in entries.values():
		if e.category != branch or e.type != "technology": continue
		if first.is_empty(): first = e.id
		if _eligible(e): return e.id
	return first

func _focus_branch(branch: String) -> void:
	_select(_next(branch),true)

func _training_unlocks(id: String) -> PackedStringArray:
	var lines := PackedStringArray()
	for unit: Dictionary in app.state.get("military",{}).get("unit_roster",[]):
		if id not in unit.requires:
			continue
		var also := PackedStringArray()
		for other: String in unit.requires:
			if id != other and entries.has(other):
				also.append(entries[other].name_en)
		var generic_names := {"infantry":"Infantry", "spearmen":"Spear Infantry", "pikemen":"Pikemen", "elite_infantry":"Elite Retainers", "archers":"Archers", "matchlock":"Matchlock Infantry", "musketeers":"Musketeers", "heavy_cavalry":"Heavy Cavalry", "mounted_gunners":"Mounted Gunners"}
		var text := ("Foreign study    " if unit.foreign else "Recruit    ") + str(generic_names.get(str(unit.id), unit.name))
		if not also.is_empty():
			text += "  ·  Also needs " + " + ".join(also)
		if not unit.get("buildings",[]).is_empty():
			text += "  ·  Local " + " + ".join(unit.buildings).replace("Yari School", "Spear School")
		lines.append(text)
	return lines

func _effect_value(key: String, amount: float) -> String:
	if key.begins_with("unlock_"): return "Unlocked"
	return ("+" if amount > 0 else "") + String.num(amount,2) + ("%" if key.ends_with("_pct") else "")

func _building_unlocks(id:String) -> PackedStringArray:
	var lines:=PackedStringArray()
	for building:String in building_catalog:
		var spec:Dictionary=building_catalog[building]
		if id not in spec.get("requires",[]):continue
		var maximum:=int(spec.get("max_level",0))
		var title:String={"Yari School":"Spear School","Wineyard":"Vineyard"}.get(building,building)
		var line:="Allow %s lvl %s" % [title,str(maximum) if maximum>0 else "1+ (no fixed cap)"]
		var others:=PackedStringArray()
		for other:String in spec.get("requires",[]):
			if other!=id and entries.has(other):others.append(entries[other].name_en)
		if not others.is_empty():line+="; also requires "+" + ".join(others)
		lines.append(line)
	return lines

func _summary(e: Dictionary) -> PackedStringArray:
	var lines := PackedStringArray([e.name_en,e.description_en])
	for j in [1,2,3]:
		var key := str(e.get("effect_%d_key"%j,""))
		if key.is_empty(): continue
		lines.append("%s    %s" % [EFFECTS.get(key,key.capitalize()),_effect_value(key,float(e["effect_%d_value"%j]))])
	lines.append_array(_building_unlocks(e.id))
	return lines

func _describe(e: Dictionary) -> String:
	var lines := _summary(e)
	lines.append("Available from %d  ·  %s" % [e.available_from_year,("Automatic innovation" if e.type == "innovation" else "%d research points" % e.research_cost_points)])
	if float(e.get("specialization_multiplier",1))>1:lines.append("Specialization surcharge: +%.0f%%. This branch is at least three technologies ahead of another group. Advance the other branches to reduce it." % ((float(e.specialization_multiplier)-1)*100))
	for id: String in _requirements(e):
		lines.append(("Known    " if id in info.known else "Needs    ") + entries[id].name_en)
	if e.type == "innovation":
		lines.append("Base chance %.1f%% per month. One neighbour bonus of +%.1f percentage points." % [e.innovation_monthly_chance_pct,e.neighbor_innovation_bonus_pp])
		lines.append("Automatic rolls use the first day of each month. Newly met conditions apply next month.")
	else:
		lines.append_array(_training_unlocks(e.id))
		lines.append("Neighbour diffusion %.1f%% per month if eligible and known across a land border." % e.technology_diffusion_monthly_chance_pct)
		for child: Dictionary in entries.values():
			if child.parent_technology_id == e.id: lines.append("Innovation    " + child.name_en)
	if e.id not in info.known: lines.append("Monthly chance  %.1f%%" % _chance(e))
	return "\n".join(lines)

func _card_design(id: String, e: Dictionary) -> void:
	var b: Button = cards[id]
	var known: bool = id in info.known
	var active: bool = info.active == id
	var ready := _eligible(e)

	var skin := _skin("gold" if ready else "disabled",3)
	var shade := S.INK if known or active else (Color("#251906") if ready else Color("#ddd9ca"))
	if known or active:
		skin = _skin("gold",3)
		skin.modulate_color = Color("#519074") if known else Color("#4bafee")
	b.add_theme_stylebox_override("normal",skin)
	var label: Label = b.get_node("Title")
	label.text = ("✓  " if known else ("▶  " if active else "")) + e.name_en
	label.add_theme_color_override("font_color",shade)
	label.add_theme_color_override("font_shadow_color",Color.TRANSPARENT if ready else Color("#101519"))
	b.tooltip_text = _describe(e)
	b.set_meta("shade",shade)
	if b.is_hovered(): _highlight(b)

func _selection(b: Button, linked: bool) -> void:
	if b.name == selected or linked:
		var frame := S._rail(Color.TRANSPARENT,S.INK if b.name == selected else S.GOLD,4)
		frame.set_border_width_all(2 if b.name == selected else 1)
		frame.content_margin_top = 0
		frame.content_margin_bottom = 0
		var mark := Panel.new()
		mark.name = "Selected"
		mark.mouse_filter = MOUSE_FILTER_IGNORE
		mark.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
		mark.add_theme_stylebox_override("panel",frame)
		b.add_child(mark)

func _highlight(b: Button) -> void:
	b.get_node("Title").add_theme_color_override("font_color",S.INK)
func _restore(b: Button) -> void:
	b.get_node("Title").add_theme_color_override("font_color",b.get_meta("shade"))

func _list_innovations() -> void:
	_clear(innovations)
	var possible: Array = []
	for e: Dictionary in entries.values():
		if e.type != "innovation": continue
		if possibilities.selected == 1 or (possibilities.selected == 2 and e.id in info.known) or (possibilities.selected == 0 and _eligible(e)):
			possible.append(e)
	if possible.is_empty() and possibilities.selected == 0:
		_text(innovations,"No eligible discoveries yet",14,S.MUTED)
		var parent: String = selected if cards.has(selected) else entries[selected].parent_technology_id
		for e: Dictionary in entries.values():
			if e.parent_technology_id == parent: possible.append(e)
	if possible.is_empty(): _text(innovations,"No discoveries yet",14,S.MUTED)
	for e: Dictionary in possible:
		var b := Button.new()
		b.name = e.id
		b.clip_text = true
		b.custom_minimum_size.y = 30
		b.add_theme_stylebox_override("normal",_skin("header" if selected == e.id else "alternate",3))
		b.add_theme_stylebox_override("hover",_skin("button_hover",3))
		b.tooltip_text = _describe(e)
		b.pressed.connect(_select.bind(e.id,false))
		innovations.add_child(b)
		var row := _row(b,6)
		row.set_anchors_and_offsets_preset(PRESET_FULL_RECT,PRESET_MODE_MINSIZE,5)
		row.mouse_filter = MOUSE_FILTER_IGNORE
		row.add_child(S.icon("culture",16))
		var title := _text(row,e.name_en,14)
		title.clip_text = true
		title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
		_flex(title)
		var status := "Known" if e.id in info.known else ("%.1f%%" % _chance(e) if _eligible(e) else "Locked")
		_text(row,status,13,S.POSITIVE if e.id in info.known else S.GOLD)

func _select(id: String, focus := false, refreshed := false) -> void:
	selected = id
	var e: Dictionary = entries[id]
	var required := _requirements(e)
	for b: Button in cards.values():
		var marker := b.get_node_or_null("Selected")
		if marker:
			b.remove_child(marker)
			marker.queue_free()
		_selection(b,str(b.name) in required)
	if focus and cards.has(selected): lists.ensure_control_visible.call_deferred(cards[selected])
	# Preserve the innovation list and its scroll position during inspection.
	if refreshed or (possibilities.selected == 0 and not innovations.has_node(id)):
		_list_innovations()
	else:
		for item in innovations.get_children():
			if item is Button: item.add_theme_stylebox_override("normal",_skin("header" if item.name == id else "alternate",3))
	heading.text = e.name_en
	heading.tooltip_text = _describe(e)
	art.texture = Art.research(e)
	art.accessibility_name = e.name_en
	art.tooltip_text = "\n".join(_summary(e))
	_clear(details)
	detail_scroll.scroll_vertical = 0
	var known: bool = id in info.known
	var innovation: bool = e.type == "innovation"
	var state := "Known" if known else ("Available" if _eligible(e) else "Locked")
	if info.active == id: state = "Researching"
	var cost := "Automatic innovation" if innovation else ("%d / %d RP" % [info.progress.get(id,0),e.research_cost_points])
	var line := _text(details,"%s   ·   %d   ·   %s" % [state,e.available_from_year,cost],14,S.POSITIVE if known else S.GOLD,true)
	line.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for j in [1,2,3]:
		var key := str(e.get("effect_%d_key"%j,""))
		if key.is_empty(): continue
		var amount := float(e["effect_%d_value"%j])
		var row := _row(details)
		_flex(_text(row,EFFECTS.get(key,key.capitalize()),14))
		_text(row,_effect_value(key,amount),14,S.POSITIVE,true)
	for unlock:String in _building_unlocks(id):
		var benefit:=_text(details,unlock,13,S.GOLD)
		benefit.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	for unlock in _training_unlocks(id):
		var benefit := _text(details,unlock,13,S.GOLD)
		benefit.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for req: String in _requirements(e):
		var b := Button.new()
		b.text = ("Known    " if req in info.known else "Needs    ") + entries[req].name_en
		b.flat = true
		b.clip_text = true
		b.alignment = HORIZONTAL_ALIGNMENT_LEFT
		b.add_theme_stylebox_override("normal",StyleBoxEmpty.new())
		b.add_theme_stylebox_override("hover",StyleBoxEmpty.new())
		b.add_theme_font_size_override("font_size",13)
		b.add_theme_color_override("font_color",S.POSITIVE if req in info.known else S.NEGATIVE)
		b.tooltip_text = "Inspect prerequisite\n" + _describe(entries[req])
		b.pressed.connect(_select.bind(req,true))
		details.add_child(b)
	if not known:
		var message := "Automatic discovery" if innovation else "Neighbour diffusion"
		var chance := _text(details,"%s   %s%% / month" % [message,str(_chance(e))],13,S.INK)
		chance.tooltip_text = _describe(e)
		chance.mouse_filter = MOUSE_FILTER_STOP
	var description := _text(details,e.description_en,13,Color("#d2c8ab"))
	description.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	description.mouse_filter = MOUSE_FILTER_STOP
	description.tooltip_text = _describe(e)
	_update_order()

func _update_order() -> void:
	var e: Dictionary = entries[selected]
	var own: bool = country == app.state.player_tag
	var eligible := _eligible(e)
	var tech: bool = e.type == "technology"
	var unchanged: bool = info.active == e.id and info.sponsor == sponsor
	for id: String in SPONSORS:
		var b: Button = sponsor_buttons[id]
		b.set_pressed_no_signal(sponsor == id)
		b.disabled = not own or not tech or not eligible or pending
		b.text = ("●   " if id == sponsor else "○   ") + SPONSORS[id][0]
		var bonus: bool = e.category in SPONSORS[id]
		b.add_theme_color_override("font_color",S.GOLD if bonus else S.INK)
		b.add_theme_color_override("font_pressed_color",S.GOLD if bonus else S.INK)
	action.disabled = not own or not eligible or not tech or unchanged or pending
	action.tooltip_text = _describe(e)
	estimate.text = ""
	if not info.get("alive",true):
		action.text = "No territory"
	elif not own:
		action.text = "Viewing another nation"
		estimate.text = "Read only"
	elif selected in info.known:
		action.text = "Discovered"
	elif not tech:
		action.text = "Automatic innovation"
		estimate.text = "Chance   %s%% / month" % str(_chance(e))
	elif not eligible:
		action.text = "Locked"
		estimate.text = "From %d" % e.available_from_year if info.year < e.available_from_year else "Prerequisites missing"
	else:
		action.text = "Start Research" if info.active == "" else ("Switch Research" if info.active != e.id else ("In progress" if unchanged else "Change Sponsor"))
		var bonus := 10. if e.category in SPONSORS[sponsor] else 0.
		var speed := float(info.monthly_points) + float(info.monthly_base)*(bonus-float(info.sponsor_pct))/100.
		var remaining := maxf(0.,float(e.research_cost_points)-float(info.points)-float(info.progress.get(selected,0)))
		estimate.text = ("Ready now" if remaining == 0 else "~%d months" % ceili(remaining/maxf(1.,speed))) + ("   +10%" if bonus else "")
		action.tooltip_text += "\nSwitching retains invested points. A matching sponsor adds 10% of the monthly base."
	estimate.tooltip_text = action.tooltip_text
	estimate.mouse_filter = MOUSE_FILTER_STOP

func _start() -> void:
	if action.disabled or pending: return
	pending = true
	_update_order()
	await app._act("research",{"technology":selected,"sponsor":sponsor})
	pending = false
	if is_inside_tree() and not is_queued_for_deletion(): _reload()
