extends VBoxContainer
## All prices and effects come from the same C++ checks that accept orders.
const Native = preload("res://ui/native_campaign.gd")
const Ink = preload("res://ui/title_style.gd")
const Art = preload("res://ui/japan_house_art.gd")
const MISSIONS := ["patrol", "escort", "fishing"]
const TITLES := ["Sea patrol", "Convoy escort", "Fishing grounds"]
const PREVIEWS := [
	"Military skill reduces local unrest and raises harbor dues.",
	"Diplomacy improves the clan’s trade income from profitable routes.",
	"Administration and local fisheries increase monthly port sales."
]
const GOOD := Color("#b2e2ad")
const WARN := Color("#ffc598")
var app: Control
var model: Dictionary = {}
var port_id := ""
var officer_id := ""
var ports := OptionButton.new()
var commanders := OptionButton.new()
var portrait := TextureRect.new()
var heading: Label
var summary: Label
var port_info: Label
var skills: Label
var hint: Label
var build: Button
var hire: Button
var recall: Button
var cards := {}
var stamp := -1
var next_poll := 0
var pending := false


func open(host: Control) -> void:
	var body: VBoxContainer = host._dialog("Maritime Command")
	var window: AcceptDialog = body.get_meta("dialog")
	window.name = "MaritimeCommand"
	window.theme = Ink.make()
	window.theme.default_font_size = 15
	window.theme.set_stylebox("panel","AcceptDialog",Ink.plate("#0d1d19","#ca9e55",2,12))
	body.add_child(self)
	configure(host,Native.invoke("maritime"))
	host.PopupLayout.show_body(body)

func _row(parent: Control, gap: int = 10) -> HBoxContainer:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation",gap)
	parent.add_child(row)
	return row

func _copy(parent: Control, value: String, px: int, color: Color, serif: bool = false) -> Label:
	var label := Ink.label(parent,value,px,color,serif)
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	return label

func _art(parent: Control, cell: int, span: Vector2) -> void:
	var texture := Art.tile("maritime",cell,2,2)
	var picture := TextureRect.new()
	picture.name = "MaritimeArt"+str(cell)
	picture.texture = texture
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.custom_minimum_size = span
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(picture)

func _picker(parent: Control, picker: OptionButton, id: String) -> void:
	picker.name = id
	picker.fit_to_longest_item = false
	picker.clip_text = true
	picker.custom_minimum_size = Vector2(188,34)
	picker.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	picker.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	picker.alignment = HORIZONTAL_ALIGNMENT_LEFT
	parent.add_child(picker)

func configure(host: Control, initial: Dictionary) -> void:
	app = host
	name = "MaritimeOrders"
	custom_minimum_size.x = clampf(host.get_window().get_visible_rect().size.x-110,670,822)
	add_theme_constant_override("separation",9)

	var masthead := _row(self,16)
	_art(masthead,0,Vector2(150,100))
	var stats := VBoxContainer.new()
	stats.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	masthead.add_child(stats)
	heading = _copy(stats,"",22,Ink.IVORY,true)
	summary = _copy(stats,"",15,Ink.GOLD)
	var actions := _row(stats)
	_picker(actions,ports,"HarborSelector")
	ports.item_selected.connect(_port_selected)
	build = app._button(actions,"Build Harbor",_build)
	build.name = "BuildHarbor"
	build.custom_minimum_size.x = 197
	port_info = _copy(self,"",15,Ink.MUTED)
	var officers := _row(self)
	portrait.custom_minimum_size = Vector2(54,58)
	portrait.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	portrait.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	officers.add_child(portrait)
	var select := VBoxContainer.new()
	select.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	officers.add_child(select)
	_picker(select,commanders,"AdmiralSelector")
	commanders.item_selected.connect(_admiral_selected)
	skills = _copy(select,"",14,Ink.MUTED)
	hire = app._button(officers,"Hire admiral",_hire)
	hire.name = "HireAdmiral"
	recall = app._button(officers,"Recall",_recall)
	recall.name = "RecallAdmiral"
	for b in [hire,recall]: b.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	var options := _row(self)
	for i in 3:
		var key: String = MISSIONS[i]
		var frame := PanelContainer.new()
		frame.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		frame.name = key.capitalize()
		options.add_child(frame)
		var col := VBoxContainer.new()
		col.add_theme_constant_override("separation",5)
		frame.add_child(col)
		_art(col,i+1,Vector2(0,116))
		var title := _copy(col,TITLES[i],18,Ink.IVORY,true)
		var effect := _copy(col,"",15,GOOD)
		effect.size_flags_vertical = Control.SIZE_EXPAND_FILL
		var ledger := _copy(col,"",14,Ink.MUTED)
		var command: Button = app._button(col,"Assign",_post.bind(key))
		command.name = "Order"+key.capitalize()
		for line in [title,effect,ledger]: line.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
		cards[key] = {"frame":frame,"effect":effect,"ledger":ledger,"command":command}
	hint = _copy(self,"",14,Ink.MUTED)
	display(initial)

func _process(_delta: float) -> void:
	if pending or not is_visible_in_tree() or not is_instance_valid(app): return
	if Time.get_ticks_msec()<next_poll or int(app.state.get("day",0))==stamp: return
	pending = true
	app._after_day(self,_refresh)

func _refresh() -> void:
	pending = false
	if not is_inside_tree() or is_queued_for_deletion():return
	display(Native.invoke("maritime"))

func _option(picker: OptionButton, id: String, label: String, chosen: String) -> void:
	picker.add_item(label)
	picker.set_item_metadata(picker.item_count-1,id)
	if id==chosen: picker.select(picker.item_count-1)

func display(data: Dictionary) -> void:
	stamp = int(app.state.get("day",0))
	next_poll = Time.get_ticks_msec()+500
	model = data
	var sites: Dictionary = model.get("ports",{})
	var people: Dictionary = model.get("admirals",{})
	var posts: Dictionary = model.get("posts",{})
	heading.text = "Maritime Command    ·    %d / %d admirals" % [people.size(),model.get("limit",3)]
	summary.text = "%0.2f gold    ·    Ports +%.2f    ·    Trade +%d%%    ·    Upkeep %.2f / mo" % [
		model.get("treasury",0),model.get("dues",0),model.get("trade_pp",0),model.get("upkeep",0)]
	ports.clear()
	var ids := sites.keys()
	ids.sort_custom(func(a,b):
		if int(sites[a].level)!=int(sites[b].level): return int(sites[a].level)>int(sites[b].level)
		return str(sites[a].name).naturalnocasecmp_to(str(sites[b].name))<0)
	if not sites.has(port_id):
		port_id = "" if ids.is_empty() else str(ids[0])
		for id: String in ids:
			if sites[id].blocked=="": port_id=id; break
		officer_id = ""
	for id: String in ids:
		var status: String = "  ·  "+TITLES[MISSIONS.find(posts[id].mission)] if posts.has(id) else ""
		_option(ports,id,"%s  ·  Lv %d%s" % [sites[id].name,sites[id].level,status],port_id)
	ports.disabled = sites.is_empty()
	if ports.disabled: ports.add_item("No coastal provinces")
	if not people.has(officer_id): officer_id=""
	_choose_officer()

func _choose_officer() -> void:
	var people: Dictionary = model.get("admirals",{})
	if officer_id=="":
		officer_id = str(model.get("posts",{}).get(port_id,{}).get("person",""))
		if officer_id.is_empty():
			for id: String in people:
				if not people[id].has("base"): officer_id=id; break
		if officer_id.is_empty() and not people.is_empty(): officer_id=people.keys()[0]
	commanders.clear()
	for id: String in people:
		var station := str(model.ports[people[id].base].name) if people[id].has("base") else "At court"
		_option(commanders,id,"%s  ·  %s" % [people[id].name,station],officer_id)
	commanders.disabled = people.is_empty()
	if commanders.disabled: commanders.add_item("No admirals at court")
	_update_cards()

func _update_cards() -> void:
	var site: Dictionary = model.get("ports",{}).get(port_id,{})
	var person: Dictionary = model.get("admirals",{}).get(officer_id,{})
	var post: Dictionary = model.get("posts",{}).get(port_id,{})
	var construction: Dictionary = site.get("build",{})
	build.text = ("%s Harbor   %.2f" % ["Upgrade" if int(site.get("level",0)) else "Build",construction.get("cost",0)]) if not site.is_empty() else "Build Harbor"
	build.disabled = not construction.get("ok",false)
	build.tooltip_text = str(construction.get("message","Requires a coastal province.")) if build.disabled else "Spend %.2f gold. Completion in %d days." % [construction.cost,construction.days]
	hire.text = "Hire admiral   %.2f" % model.get("hire_cost",50)
	hire.disabled = model.get("hire_block","Unavailable")!=""
	hire.tooltip_text = str(model.get("hire_block","")) if hire.disabled else "Hire a new admiral for %.2f gold. Up to three may serve." % model.get("hire_cost",50)
	recall.disabled = post.is_empty()
	recall.tooltip_text = "No command at this harbor." if recall.disabled else "Return %s to court for free." % model.admirals[post.person].name
	var target := str(site.get("name","No coastline"))
	port_info.text = "%s    ·    Harbor %d / 10    ·    Fishery %d    ·    Unrest %.1f" % [target,site.get("level",0),site.get("fishery",0),site.get("unrest",0)]
	if not post.is_empty(): port_info.text += "    ·    "+str(model.admirals[post.person].name)+" on duty"
	portrait.visible = false
	if not person.is_empty():
		var stats: Dictionary = person.skills
		skills.text = "ADM %d    ·    DIP %d    ·    MIL %d" % [stats.administrative,stats.diplomatic,stats.military]
		portrait.texture = Art.portrait(person)
		portrait.visible = portrait.texture!=null
	else: skills.text="One admiral per completed Harbor."
	var blocked := str(site.get("blocked",model.get("message","Acquire a coastal province to establish a command.")))
	if blocked!="" and not site.is_empty() and build.disabled: blocked+="  "+build.tooltip_text
	if blocked=="" and person.is_empty(): blocked=hire.tooltip_text
	if blocked=="" and not post.is_empty() and post.person!=officer_id: blocked="Recall the current port commander before replacing them."
	if blocked=="" and person.get("base",port_id)!=port_id: blocked="Recall this admiral from "+str(model.ports[person.base].name)+" first."
	var quotes: Dictionary = site.get("quotes",{}).get(officer_id,{})
	for index in 3:
		var key: String = MISSIONS[index]
		var card: Dictionary = cards[key]
		var q: Dictionary = quotes.get(key,{})
		var active: bool = post.get("mission","")==key
		var button: Button = card.command
		card.frame.add_theme_stylebox_override("panel",Ink.plate("#1b332a" if active else "#11231d","#e9bc6d" if active else "#766440",2 if active else 1,9))
		card.effect.text = PREVIEWS[index]
		card.ledger.text = ""
		button.text = "On duty" if active else "Assign"
		if not q.is_empty():
			match key:
				"patrol": card.effect.text = "−%.2f local unrest / mo" % q.unrest
				"escort": card.effect.text = "+%d%% trade  ·  %d%% clan cap" % [q.trade_pp,model.trade_limit]
				"fishing": card.effect.text = "+%.2f in port sales / mo" % q.dues
			card.ledger.text = ("Dues +%.2f   ·   " % q.dues if key!="fishing" else "")+"Upkeep %.2f" % q.upkeep
			if not active: button.text = ("Assign" if post.is_empty() else "Switch")+"   %.2f gold" % q.cost
		var reason := str(q.get("reason",blocked))
		button.disabled = active or q.is_empty() or reason!=""
		button.tooltip_text = (reason+"\n" if reason!="" else "")+PREVIEWS[index]
	hint.text = blocked if blocked!="" else "Dues are monthly trade before national modifiers. Assignments and switches cost gold once. Orders settle next month."
	hint.add_theme_color_override("font_color",WARN if blocked!="" else Ink.MUTED)

func _port_selected(index: int) -> void:
	port_id = str(ports.get_item_metadata(index))
	officer_id = ""
	_choose_officer()

func _admiral_selected(index: int) -> void:
	officer_id = str(commanders.get_item_metadata(index))
	_update_cards()

func _post(mission: String) -> void:
	await app._act("maritime_order",{"action":"post","province":port_id,"person":officer_id,"mission":mission})
	_refresh()

func _recall() -> void:
	await app._act("maritime_order",{"action":"recall","province":port_id,"person":model.posts[port_id].person})
	_refresh()

func _hire() -> void:
	await app._act("hire_person",{"role":"admiral"})
	officer_id = ""
	_refresh()

func _build() -> void:
	await app._act("build",{"province":port_id,"building":"Harbor"})
	_refresh()
