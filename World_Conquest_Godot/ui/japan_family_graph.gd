extends PanelContainer
## Keep the person being inspected in the middle. Unlinked cadets stay
## accessible in their own branches without inventing a common ancestor.
const Native = preload("res://ui/native_campaign.gd")
const S = preload("res://ui/economy_style.gd")
const Art = preload("res://ui/japan_house_art.gd")
const BLUE := Color("#88bed9")
const JADE := Color("#8bd6b8")
const ROLES := ["ruler","heir","regent","consort","retired_ruler","dowager","adopted","cadet","child","advisor","general","admiral","envoy"]
const PAGE := 3

var app: Control
var dynasty := ""
var persons: Dictionary
var selected := ""
var head := ""
var history: Array[Dictionary] = []
var branches: Array = []
var connections := {}
var edges: Array[Dictionary] = []
var boxes := {}
var pages := {}
var roster: Tree
var rows := {}
var picker: OptionButton
var search: LineEdit
var title: Label
var totals: Label
var back: Button
var home: Button
var visit: Button
var board: Control
var waiting := false
var stamp := ""

func setup(host: Control, family: String, records: Dictionary) -> void:
	app = host
	dynasty = family
	theme = S.make_theme()
	size_flags_vertical = SIZE_EXPAND_FILL
	var space := host.get_window().get_visible_rect().size if host else get_window().get_visible_rect().size
	custom_minimum_size = (space - Vector2(90,160)).clamp(Vector2(925,510),Vector2(1120,600))
	_skin(self,"panel","frame",10)
	var layout := HBoxContainer.new()
	add_child(layout)
	var side := VBoxContainer.new()
	side.custom_minimum_size.x = 244 if custom_minimum_size.x > 1000 else 218
	side.add_theme_constant_override("separation",7)
	layout.add_child(side)
	var top := _banner(side,0)
	top.custom_minimum_size.y = 90
	title = _label(top,"",21,S.INK,true)
	totals = _label(top,"",13,S.GOLD)
	picker = OptionButton.new()
	picker.name = "Branches"
	picker.fit_to_longest_item = false
	picker.clip_text = true
	picker.add_theme_font_size_override("font_size",15)
	picker.tooltip_text = "Each branch groups people connected by a recorded family tie."
	picker.item_selected.connect(func(_i: int): _filter())
	side.add_child(picker)
	search = LineEdit.new()
	search.name = "Search"
	search.placeholder_text = "Find a name or role"
	search.clear_button_enabled = true
	search.add_theme_font_size_override("font_size",15)
	search.text_changed.connect(func(_text: String): _filter())
	side.add_child(search)
	roster = Tree.new()
	roster.name = "Directory"
	roster.hide_root = true
	roster.allow_reselect = true
	roster.scroll_horizontal_enabled = false
	roster.size_flags_vertical = SIZE_EXPAND_FILL
	roster.add_theme_font_size_override("font_size",14)
	roster.item_selected.connect(_picked)
	side.add_child(roster)
	var right := VBoxContainer.new()
	right.size_flags_horizontal = SIZE_EXPAND_FILL
	right.add_theme_constant_override("separation",6)
	layout.add_child(right)
	var bar := HBoxContainer.new()
	right.add_child(bar)
	var heading := _label(bar,"Family tree",21,S.INK,true)
	heading.size_flags_horizontal = SIZE_EXPAND_FILL
	back = _button(bar,"Back",_go_back)
	home = _button(bar,"House head",_go_home)
	visit = _button(bar,"",_visit)
	visit.custom_minimum_size.x = 180
	visit.clip_text = true
	board = Control.new()
	board.name = "Kinship"
	board.size_flags_vertical = SIZE_EXPAND_FILL
	board.resized.connect(_paint)
	board.draw.connect(_draw_links)
	right.add_child(board)
	var legend := HBoxContainer.new()
	legend.alignment = BoxContainer.ALIGNMENT_CENTER
	legend.add_theme_constant_override("separation",20)
	right.add_child(legend)
	for pair in [["━  Parent",S.GOLD],["━  Adoption",JADE],["━  Spouse",BLUE],["┄  Former spouse",BLUE]]:
		legend.add_child(S.label(pair[0],13,pair[1]))
	configure(records)
	if app:
		stamp = _period()
		app.day_advanced.connect(_check_date)
		get_window().focus_entered.connect(_check_date)

func _skin(control: Control, state: String, kind: String, pad: int) -> void:
	var plate := S._plate(kind).duplicate() as StyleBoxTexture
	plate.set_content_margin_all(pad)
	control.add_theme_stylebox_override(state,plate)

func _button(parent: Control, value: String, action: Callable) -> Button:
	var b := Button.new()
	b.text = value
	b.add_theme_font_size_override("font_size",15)
	b.custom_minimum_size.y = 32
	_skin(b,"normal","button",6)
	_skin(b,"hover","button_hover",6)
	_skin(b,"pressed","button_pressed",6)
	_skin(b,"disabled","disabled",6)
	b.pressed.connect(action)
	parent.add_child(b)
	return b

func _label(parent: Control, text: String, pixels: int, color: Color, bold := false) -> Label:
	var label := S.label(text,pixels,color,bold)
	label.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	label.clip_text = true
	parent.add_child(label)
	return label

func _banner(parent: Control, slot: int) -> VBoxContainer:
	var panel := S.panel("header")
	_skin(panel,"panel","header",3)
	parent.add_child(panel)
	var art := TextureRect.new()
	art.texture = Art.scene(slot)
	art.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	art.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	panel.add_child(art)
	var veil := TextureRect.new()
	var gradient := GradientTexture2D.new()
	gradient.gradient = Gradient.new()
	gradient.gradient.colors = PackedColorArray([Color("#0c171cfa"),Color("#0c171c18")])
	veil.texture = gradient
	veil.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	panel.add_child(veil)
	var lines := VBoxContainer.new()
	lines.alignment = BoxContainer.ALIGNMENT_CENTER
	lines.add_theme_constant_override("separation",3)
	var margin := MarginContainer.new()
	margin.add_theme_constant_override("margin_left",12)
	panel.add_child(margin)
	margin.add_child(lines)
	panel.mouse_filter = MOUSE_FILTER_IGNORE
	for node: Control in [art,veil,margin,lines]: node.mouse_filter = MOUSE_FILTER_IGNORE
	return lines

func _period() -> String:
	var d: Dictionary = app.state.get("date",{})
	var c: Dictionary = app.state.get("countries",{}).get(app.state.get("player_tag",""),{})
	return str([d.get("year"),d.get("month"),c.get("household_people"),c.get("court_people",[]).size(),
		app.state.get("developer",{}).get("show_person_chances",false)])

func _check_date() -> void:
	if not waiting and is_visible_in_tree() and stamp != _period():
		_request(dynasty,selected)

func _request(family: String, id: String) -> void:
	if waiting or not app: return
	waiting = true
	app._after_day(self,_reload.bind(family,id))

func _reload(family: String, id: String) -> void:
	waiting = false
	var result := Native.invoke("dynasty",{"dynasty":family})
	if not result.get("ok",false): return
	stamp = _period()
	if family != dynasty:
		dynasty = family
		search.clear()
		picker.clear()
	selected = id
	configure(result.get("persons",{}))

func _rank(id: String) -> int:
	var p: Dictionary = persons[id]
	var score := 0 if p.get("dynasty") == dynasty else 20
	if not p.get("alive",true): score += 10
	if app and p.get("country") != app.state.get("player_tag"): score += 3
	var roles: Array = p.get("roles",[])
	return score + (0 if "ruler" in roles else 1 if "heir" in roles else 2)

func _earlier(a: String, b: String) -> bool:
	var aa := int(persons[a].get("birth_year",0))
	var bb := int(persons[b].get("birth_year",0))
	if aa == bb: return str(persons[a].name).naturalnocasecmp_to(persons[b].name) < 0
	return aa < bb

func _link(a: String, b: String, kind: String) -> void:
	if not persons.has(a) or not persons.has(b) or a == b or connections[a].has(b): return
	edges.append({"a":a,"b":b,"kind":kind})
	connections[a][b] = kind
	connections[b][a] = kind

func configure(records: Dictionary) -> void:
	persons = records
	connections.clear()
	edges.clear()
	branches.clear()
	var ids := persons.keys()
	ids.sort_custom(func(a: String,b: String):
		return _earlier(a,b) if _rank(a) == _rank(b) else _rank(a) < _rank(b))
	var living := 0
	for id: String in ids:
		connections[id] = {}
		if persons[id].get("alive",true): living += 1
	for id: String in ids:
		var p: Dictionary = persons[id]
		_link(p.get("adopted_by",""),id,"adopted")
		for parent: String in p.get("parents",[]): _link(parent,id,"parent")
		var spouse: String = p.get("partner","")
		var current: bool = p.get("alive",true) and persons.get(spouse,{}).get("alive",true)
		_link(id,spouse,"spouse" if current else "former")
	for id: String in ids:
		for former: String in persons[id].get("previous_partners",[]): _link(id,former,"former")
	var visited := {}
	for id: String in ids:
		if visited.has(id): continue
		var group := [id]
		visited[id] = true
		var cursor := 0
		while cursor < group.size():
			for kin: String in connections[group[cursor]]:
				if not visited.has(kin):
					group.append(kin)
					visited[kin] = true
			cursor += 1
		branches.append(group)
	title.text = dynasty
	totals.text = "%d living   ·   %d deceased" % [living,ids.size()-living]
	head = "" if ids.is_empty() else ids[0]
	if not persons.has(selected):
		selected = head
		pages.clear()
	home.text = "House head" if not head.is_empty() and "ruler" in persons[head].get("roles",[]) else "First record"
	var prior := picker.selected
	picker.clear()
	picker.add_item("All branches  ·  %d" % branches.size())
	for i in branches.size():
		var group: Array = branches[i]
		picker.add_item("%s  ·  %d" % [persons[group.front()].name,group.size()])
	picker.select(clampi(prior,0,branches.size()))
	_filter()
	_paint()

func _role(p: Dictionary) -> String:
	for role in ROLES:
		if role in p.get("roles",[]): return role.capitalize()
	return "Relative"

func _origin(p: Dictionary) -> String:
	match p.get("provenance","generated"):
		"generated": return "Household record"
		"authored_historical": return "Historical"
		"imported_scenario_unverified": return "Household record"
	return "Household record"

func _age(p: Dictionary) -> String:
	return ("Age %d" if p.get("alive",true) else "Died at %d") % int(p.get("age",0))

func _skills(p: Dictionary) -> String:
	var skills: Dictionary = p.get("skills",{})
	return "ADM %d   DIP %d   MIL %d" % [skills.get("administrative",0),skills.get("diplomatic",0),skills.get("military",0)]

func _life(p: Dictionary) -> String:
	var born := "Born " + ("c. " if p.get("birth_precision") == "estimated" else "") + str(p.get("birth_year","?"))
	if p.has("death_year"): born += "   ·   Died " + str(p.death_year)
	return born

func _bio(id: String) -> String:
	var p: Dictionary = persons[id]
	var lines := PackedStringArray([p.name + "   ·   " + _role(p),_life(p) + "   ·   " + _age(p),
		"House of " + str(p.get("dynasty","Unknown")),_skills(p),"Legitimacy: %.1f%%" % p.get("legitimacy",100)])
	var tag: String = p.get("branch","")
	if app and not tag.is_empty():
		lines.append("Branch   " + str(app.state.get("countries",{}).get(tag,{}).get("name",tag)))
	for parent: String in p.get("parents",[]):
		if persons.has(parent): lines.append("Parent   " + str(persons[parent].name))
	for other: String in connections[id]:
		var relation: String = connections[id][other]
		if relation == "parent": continue
		if relation == "adopted": relation = "Adopted by" if p.get("adopted_by") == other else "Adopted child"
		if relation == "former": relation = "Former spouse"
		lines.append(relation.capitalize() + "   " + str(persons[other].name))
	lines.append(_origin(p))
	if not str(p.get("source","")).is_empty(): lines.append(p.source)
	if p.has("monthly_death_chance") and p.get("alive",true):
		lines.append("Monthly mortality   %.3f%%" % (100.0*float(p.monthly_death_chance)))
	return "\n".join(lines)

func _filter() -> void:
	rows.clear()
	roster.clear()
	var root := roster.create_item()
	var needle := search.text.strip_edges().to_lower()
	var candidates: Array = branches if picker.selected <= 0 else [branches[picker.selected-1]]
	for group: Array in candidates:
		for id: String in group:
			var p: Dictionary = persons[id]
			if not needle.is_empty() and not needle in str([p.name,p.get("roles",[]),p.get("dynasty","")]).to_lower(): continue
			var row := roster.create_item(root)
			rows[id] = row
			row.set_metadata(0,id)
			row.set_text(0,str(p.name))
			row.set_text_overrun_behavior(0,TextServer.OVERRUN_TRIM_ELLIPSIS)
			row.set_icon(0,Art.portrait(p))
			row.set_icon_max_width(0,36)
			if not p.get("alive",true):
				row.set_icon_modulate(0,Color("#a3a4ac"))
				row.set_custom_color(0,S.MUTED)
			row.set_tooltip_text(0,_bio(id))
	if rows.is_empty():
		var empty := roster.create_item(root)
		empty.set_text(0,"No matching records")
		empty.set_selectable(0,false)
	_sync_row()

func _sync_row() -> void:
	if rows.has(selected):
		rows[selected].select(0)
		roster.ensure_cursor_is_visible()

func _picked() -> void:
	var row := roster.get_selected()
	if row: _choose(str(row.get_metadata(0)))

func _remember() -> void:
	history.append({"dynasty":dynasty,"id":selected})
	if history.size() > 64: history.pop_front()

func _choose(id: String, remember := true) -> void:
	if id == selected or not persons.has(id): return
	if remember: _remember()
	selected = id
	pages.clear()
	if not rows.has(id):
		search.clear()
		picker.select(0)
		_filter()
	else:
		_sync_row()
	_paint()

func _go_back() -> void:
	if history.is_empty() or waiting: return
	var last: Dictionary = history.pop_back()
	if last.dynasty == dynasty: _choose(last.id,false)
	else: _request(last.dynasty,last.id)

func _go_home() -> void:
	_choose(head)

func _visit() -> void:
	if not app or waiting: return
	_remember()
	_request(persons[selected].dynasty,selected)

func _page(group: String, ids: Array, per_page: int, y: float, right_edge: float) -> Array:
	var count := ceili(float(ids.size())/per_page)
	if count <= 1: return ids
	var index := clampi(pages.get(group,0),0,count-1)
	var previous := _button(board,"‹",_turn.bind(group,(index+count-1)%count))
	var next := _button(board,"›",_turn.bind(group,(index+1)%count))
	previous.name = group+"Previous"
	next.name = group+"Next"
	for b in [previous,next]:
		b.custom_minimum_size = Vector2(26,24)
		b.size = Vector2(26,24)
		b.position = Vector2(right_edge-(94 if b == previous else 26),y)
		b.tooltip_text = ("Previous " if b == previous else "Next ") + group.to_lower()
	var number := _label(board,"%d/%d" % [index+1,count],13,S.INK)
	number.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	number.position = Vector2(right_edge-68,y)
	number.size = Vector2(42,24)
	number.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return ids.slice(index*per_page,(index+1)*per_page)

func _turn(group: String, page: int) -> void:
	pages[group] = page
	_paint()

func _card(id: String, caption: String, rect: Rect2, color: Color) -> void:
	var p: Dictionary = persons[id]
	var card := Button.new()
	card.name = "Person_"+id.validate_node_name()
	card.tooltip_text = _bio(id)
	preload("res://ui/character_card.gd").bind_person(card,app,id)
	card.accessibility_name = caption + " " + str(p.name)
	_skin(card,"normal","header" if id == selected else "card",3)
	_skin(card,"hover","button_hover",3)
	_skin(card,"pressed","button_pressed",3)
	board.add_child(card)
	card.position = rect.position
	card.size = rect.size
	boxes[id] = rect
	if id != selected:
		card.pressed.connect(_choose.bind(id))
		card.mouse_default_cursor_shape = CURSOR_POINTING_HAND
	var image := TextureRect.new()
	image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	image.texture = Art.portrait(p)
	image.size = Vector2.ONE * minf(rect.size.y-16.0,floorf(rect.size.x*0.32))
	image.position = Vector2(8,(rect.size.y-image.size.y)*0.5).round()
	image.mouse_filter = MOUSE_FILTER_IGNORE
	if not p.get("alive",true): image.self_modulate = Color("#949397")
	card.add_child(image)
	var lines := VBoxContainer.new()
	lines.mouse_filter = MOUSE_FILTER_IGNORE
	lines.position = Vector2(image.size.x+15,2)
	lines.size = rect.size - lines.position - Vector2(5,2)
	lines.alignment = BoxContainer.ALIGNMENT_CENTER
	lines.add_theme_constant_override("separation",2)
	card.add_child(lines)
	var compact := lines.size.x < 148
	_label(lines,caption,12,color,true)
	var pixels:=14 if compact else 16
	var person_name:=_label(lines,p.name,pixels,S.INK if p.get("alive",true) else S.MUTED,true)
	var font:=person_name.get_theme_font("font")
	while pixels>12 and font.get_string_size(p.name,HORIZONTAL_ALIGNMENT_LEFT,-1,pixels).x>lines.size.x-3:
		pixels-=1
	person_name.add_theme_font_size_override("font_size",pixels)
	_label(lines,_age(p)+"  ·  "+_role(p),12 if compact else 13,S.INK if p.get("alive",true) else Color("#dcaa99"))
	_label(lines,_skills(p),11 if compact else 12,S.GOLD)

func _row(ids: Array, y: int, h: int, caption: String, relation := true) -> void:
	var width := mini(258,floori((board.size.x-20.0)/3.0))
	var x := floori((board.size.x-(width+10)*ids.size()+10)*0.5)
	for id: String in ids:
		var adopted: bool = relation and connections[selected].get(id) == "adopted"
		var label := caption
		if adopted: label = "Adoptive parent" if caption == "Parent" else "Adopted child"
		_card(id,label,Rect2(x,y,width,h),JADE if adopted else S.GOLD)
		x += width + 10

func _section(text: String, y: int) -> void:
	var label := _label(board,text,15,S.GOLD,true)
	label.size = Vector2(board.size.x*0.45,25)
	label.position = Vector2(4,y)
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER

func _paint() -> void:
	if not board or board.size.x < 400 or board.size.y < 350: return
	for child in board.get_children():
		board.remove_child(child)
		child.queue_free()
	boxes.clear()
	back.disabled = history.is_empty()
	home.disabled = selected == head
	visit.hide()
	board.queue_redraw()
	if not persons.has(selected):
		_section("No family records available.",0)
		return
	var person: Dictionary = persons[selected]
	var other: String = person.get("dynasty","")
	if other != dynasty and not other.is_empty():
		visit.text = "Open " + other
		visit.tooltip_text = "Show the complete family of " + other
		visit.show()
	var parents := []
	var children := []
	var partners := []
	for edge in edges:
		if edge.kind in ["parent","adopted"]:
			if edge.b == selected: parents.append(edge.a)
			if edge.a == selected: children.append(edge.b)
		elif edge.a == selected or edge.b == selected:
			var id: String = edge.b if edge.a == selected else edge.a
			if edge.kind == "spouse": partners.push_front(id)
			else: partners.append(id)
	parents.sort_custom(_earlier)
	children.sort_custom(_earlier)
	var w := floori(board.size.x)
	var h := floori(board.size.y)
	var height := clampi(floori((h-137.0)/3.0),84,110)
	var middle := floori((h-height-6)*0.5)
	var lower := h-height-3
	if parents.is_empty():
		var slot := 5 if not person.get("alive",true) else 3 if person.get("age",0)<16 else 1
		var text := _banner(board,slot)
		var frame: Control = text.get_parent().get_parent()
		frame.size = Vector2(w,height+22)
		frame.position = Vector2(0,4)
		_label(text,_origin(person),13,S.GOLD)
		_label(text,person.name,22,S.INK,true)
		_label(text,_life(person)+"   ·   "+other,14,S.INK)
	else:
		_section("Parents",0)
		_row(_page("Parents",parents,PAGE,0,w),30,height,"Parent")
	var focus_width := mini(308,floori((w-58.0)*0.5))
	var start := floori((w-focus_width)*0.5) if partners.is_empty() else floori(w*0.5)-focus_width-27
	_card(selected,_origin(person),Rect2(start,middle,focus_width,height+9),S.GOLD)
	if not partners.is_empty():
		var x := start+focus_width+54
		var mate: String = _page("Partners",partners,1,middle-34,w).front()
		var former: bool = connections[selected][mate] == "former"
		_card(mate,"Former spouse" if former else "Spouse",Rect2(x,middle,focus_width,height+9),BLUE)
	if not children.is_empty():
		_section("Children" if w < 760 else "Children   ·   %d" % children.size(),lower-32)
		_row(_page("Children",children,PAGE,lower-34,w),lower,height,"Child")
	else:
		var others := []
		for branch: Array in branches:
			if selected not in branch: others.append(branch.front())
		if not others.is_empty():
			_section("Other branches",lower-32)
			_row(_page("Branches",others,PAGE,lower-34,w),lower,height,"Separate branch",false)
		else:
			_section("No children recorded",lower-32)
			var image := _banner(board,0)
			var frame: Control = image.get_parent().get_parent()
			frame.position = Vector2(0,lower)
			frame.size = Vector2(w,height)
			_label(image,"House of "+dynasty,18,S.INK,true)
			_label(image,"Select a portrait to follow a family tie.",14,S.INK)

func _draw_links() -> void:
	if not boxes.has(selected): return
	var center: Rect2 = boxes[selected]
	for edge in edges:
		if selected != edge.a and selected != edge.b: continue
		var id: String = edge.b if edge.a == selected else edge.a
		if not boxes.has(id): continue
		var target: Rect2 = boxes[id]
		var a := center.get_center()
		var b := target.get_center()
		if edge.kind in ["spouse","former"]:
			a.x = center.end.x
			b.x = target.position.x
			if edge.kind == "former": board.draw_dashed_line(a,b,BLUE,2.0,6.0)
			else: board.draw_line(a,b,BLUE,2.0)
			continue
		var above: bool = edge.b == selected
		a.y = center.position.y if above else center.end.y
		b.y = target.end.y if above else target.position.y
		var elbow := roundf(lerpf(a.y,b.y,0.64 if above else 0.30))
		var color := JADE if edge.kind == "adopted" else S.GOLD
		if edge.kind == "adopted": elbow += 6
		board.draw_polyline(PackedVector2Array([a,Vector2(a.x,elbow),Vector2(b.x,elbow),b]),color,1.8,true)
		board.draw_circle(Vector2(b.x,elbow),3,color)
