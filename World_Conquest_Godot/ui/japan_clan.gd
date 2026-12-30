extends PanelContainer
## A single household page, rebuilt on calendar changes and completed orders.
const Ink = preload("res://ui/title_style.gd")
const Art = preload("res://ui/japan_house_art.gd")
const Native = preload("res://ui/native_campaign.gd")
const PAGES := ["Succession","Education","Marriages","Legacy","Chronicle"]
const FIELDS := ["administrative","diplomatic","military"]
const MONTHS := ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
var app: Control
var data := {}
var page := 0
var chosen := {}
var result_text := ""
var changing := false
var pending_confirmation := ""
var stamp := -1
var content := VBoxContainer.new()
var slot: VBoxContainer
var section: VBoxContainer
var buttons := []
var context: VBoxContainer

func configure(host: Control) -> void:
	app = host
	name = "ClanRegister"
	theme = Ink.make()
	custom_minimum_size.x = 888
	size_flags_horizontal = SIZE_EXPAND_FILL
	add_theme_stylebox_override("panel",Ink.plate("#0b1c19","#b99a61",1,12))
	add_child(content)
	content.add_theme_constant_override("separation",10)
	visibility_changed.connect(_check)
	_check()

func _check() -> void:
	if not is_visible_in_tree() or changing or app.state.is_empty(): return
	if stamp==int(app.state.day): return
	changing = true
	app._after_day(self,_refresh)

func _process(_delta: float) -> void:
	if not is_visible_in_tree() or changing or data.is_empty(): return
	var d: Dictionary = app.state.date
	if (int(d.year)-1400)*12+int(d.month)!=int(data.month): _check()

func _refresh() -> void:
	changing = false
	if is_queued_for_deletion() or not is_inside_tree(): return
	data = Native.invoke("clan")
	stamp = int(app.state.day)
	_clear(content)
	buttons.clear()
	if not data.get("ok",false):
		_text(content,str(data.get("message","No household records.")))
		data = {}
		return
	_header()
	var band := _row(content,8)
	for role in ["ruler","heir","consort","regent"]:
		if role=="regent" and not data.clan.has("regent"): continue
		_person(band,data.clan.regent if role=="regent" else data.household[role],str(role).to_upper())
	var nav := _row(content,5)
	for i in PAGES.size():
		var tab := _button(nav,PAGES[i],_select.bind(i))
		tab.name = PAGES[i]
		tab.toggle_mode = true
		tab.size_flags_horizontal = SIZE_EXPAND_FILL
		tab.add_theme_stylebox_override("pressed",Ink.plate("#3b4432","#e9bc6a",1,7))
		buttons.append(tab)
	slot = _column(content)
	_select(page)

static func _clear(node: Node) -> void:
	for child in node.get_children():
		node.remove_child(child)
		child.queue_free()

static func _row(parent: Control, gap: int = 10) -> HBoxContainer:
	var box := HBoxContainer.new()
	box.add_theme_constant_override("separation",gap)
	parent.add_child(box)
	return box

static func _column(parent: Control) -> VBoxContainer:
	var col := VBoxContainer.new()
	col.add_theme_constant_override("separation",5)
	col.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(col)
	return col

static func _text(parent: Control, words: String, px: int = 15, color: Color = Ink.IVORY, serif: bool = false) -> Label:
	var label := Ink.label(parent,words,px,color,serif)
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.size_flags_horizontal = SIZE_EXPAND_FILL
	return label

static func _image(parent: Control, texture: Texture2D, w: int, h: int) -> TextureRect:
	var rect := TextureRect.new()
	rect.texture = texture
	rect.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	rect.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	rect.custom_minimum_size = Vector2(w,h)
	rect.size_flags_vertical = SIZE_SHRINK_CENTER
	parent.add_child(rect)
	return rect

static func _button(parent: Control, caption: String, fn: Callable, why: String = "", tip: String = "") -> Button:
	var b := Button.new()
	b.text = caption
	b.add_theme_font_size_override("font_size",15)
	b.disabled = not why.is_empty()
	b.tooltip_text = why if not why.is_empty() else tip
	b.mouse_default_cursor_shape = CURSOR_ARROW if b.disabled else CURSOR_POINTING_HAND
	b.pressed.connect(fn)
	parent.add_child(b)
	return b

func _header() -> void:
	var header := _row(content,14)
	_image(header,Art.scene(0),200,81)
	var names := _column(header)
	_text(names,"House of "+str(data.dynasty),26,Ink.IVORY,true)
	var impact:=_button(names,"Council effects   ›",func():app._nation_panel.bodies.Country.get_child(0).current_tab=app._nation_panel.bodies.Country.get_child(0).get_node("Council").get_index())
	impact.name="CouncilLink"
	impact.size_flags_horizontal=SIZE_SHRINK_BEGIN
	names.move_child(impact,1)
	_text(names,"%s   ·   Legitimacy %d / 100   ·   Renown %d" % [data.clan.origin,data.clan.legitimacy,data.clan.renown],16,Ink.GOLD)
	var actions := VBoxContainer.new()
	header.add_child(actions)
	var tree := _button(actions,"Family tree",_tree)
	tree.name = "OpenTree"
	_button(actions,"Court & ports",_court)

func _tree() -> void:
	app._after_day(self,func():preload("res://ui/dynasty_window.gd").open(app,str(data.dynasty)))

func _court() -> void:
	app._nation_panel.bodies.Country.get_child(0).current_tab=app._nation_panel.bodies.Country.get_child(0).get_node("Court").get_index()

static func _date(n: int) -> String:
	return "%s %d" % [MONTHS[(n-1)%12],1400+floori((n-1)/12.0)]

func _name(id: String) -> String:
	return str(data.people.get(id,{}).get("name","Vacant"))

func _person(parent: Control, id: String, title: String) -> void:
	var p: Dictionary = data.people.get(id,{})
	var frame := PanelContainer.new()
	frame.add_theme_stylebox_override("panel",Ink.plate("#1b3029","#776744",1,6))
	frame.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(frame)
	var row := _row(frame,7)
	if not p.is_empty():
		var portrait := _image(row,Art.portrait(p),65,79)
		portrait.tooltip_text = "%s  ·  Age %d\n%s\n%s" % [p.name,p.age,p.dynasty,str(p.get("source","Simulated courtier"))]
	var words := _column(row)
	_text(words,title if p.is_empty() else title+"   ·   "+str(int(p.age)),12,Ink.GOLD)
	if p.is_empty():
		_text(words,"Vacant",18,Ink.IVORY,true)
		return
	var title_label := _text(words,p.name,16,Ink.IVORY,true)
	title_label.max_lines_visible=2
	title_label.text_overrun_behavior=TextServer.OVERRUN_TRIM_ELLIPSIS
	title_label.tooltip_text = p.name
	_text(words,"A %d    D %d    M %d" % [p.skills.administrative,p.skills.diplomatic,p.skills.military],13,Ink.MUTED).tooltip_text="Administration · Diplomacy · Military"

func _select(i: int) -> void:
	pending_confirmation = ""
	if page!=i: result_text=""
	page = i
	for index in buttons.size(): buttons[index].set_pressed_no_signal(index==page)
	_clear(slot)
	if not result_text.is_empty():
		_text(slot,result_text,15,Ink.GOLD)
	if i==4:
		_history()
		return
	var row := _row(slot,16)
	var side := VBoxContainer.new()
	row.add_child(side)
	side.custom_minimum_size.x = 273
	_image(side,Art.scene([4,3,2,6][i]),273,100)
	var info := ["Confirm a successor or choose a regent. An appointed heir takes priority over the eldest child.",
		"Each course takes 12 months. A pupil can finish two courses, with a skill limit of 6.",
		"Each ceremony costs 35 gold. The other clan receives 10 gold. Both houses gain 20 opinion.",
		"Your starting tradition remains in force. At 30 renown you may choose one lasting legacy."][i] as String
	if i==2 and data.matches.size()==1 and data.matches[0].tag=="local":
		info="The country is united under one dynasty. Local families can still provide marriage partners."
	_text(side,info,14,Ink.MUTED)
	section = _column(row)
	match i:
		0: _succession()
		1: _education()
		2: _marriages()
		3: _legacy()

func _execute(action: String, target: String = "", field: String = "") -> void:
	if changing or not is_visible_in_tree(): return
	var token := action+"/"+target
	if pending_confirmation!=token and action in ["adopt","abdicate","legacy"]:
		if action=="adopt":
			result_text="Adopt a ten-year-old for 90 gold and replace your current heir? This ruler can adopt only once."
		elif action=="abdicate":
			result_text="Retire for 50 gold and pass the seal to "+_name(target)+"? This is permanent."
		else:
			result_text="Spend 30 renown to make the "+target+" legacy permanent?"
		_select(page)
		pending_confirmation=token
		var review := _row(slot)
		slot.move_child(review,1)
		_button(review,"Confirm",_execute.bind(action,target,field)).name="ConfirmOrder"
		_button(review,"Cancel",func():
			result_text=""
			_select(page))
		return
	changing=true
	app._after_day(self,_commit.bind(action,target,field))

func _commit(action: String, target: String, field: String) -> void:
	if not is_visible_in_tree():
		changing=false
		return
	var reply := Native.invoke("clan_order",{"action":action,"target":target,"field":field})
	result_text = str(reply.get("message",reply.get("reason","")))
	if reply.get("ok",false):
		app._render_state(Native.invoke("snapshot"))
		app._nation_panel.bodies.Country.get_child(0).household_stamp=""
		var roster=app._nation_panel.bodies.Country.get_child(0).get_node("Court").get_child(0)
		roster.stamp=""
		for key in ["Diplomacy","Finance","Society"]:
			app._nation_panel.invalidate(key)
	_refresh()

func _choice(parent: Control, key: String, values: Array, titles: Array) -> String:
	if values.is_empty(): return ""
	var picker := OptionButton.new()
	picker.name=key
	picker.fit_to_longest_item=false
	picker.clip_text=true
	picker.add_theme_font_size_override("font_size",15)
	picker.size_flags_horizontal = SIZE_EXPAND_FILL
	parent.add_child(picker)
	for line in titles: picker.add_item(line)
	var ix:=maxi(0,values.find(chosen.get(key,"")))
	picker.select(ix)
	picker.item_selected.connect(func(index: int):
		chosen[key]=values[index]
		result_text=""
		_select.call_deferred(page))
	return str(values[ix])

func _action(parent: Control, key: String, caption: String, target: String = "", why: String = "", tip: String = "") -> void:
	var cost := int(data.costs.get(key,0))
	var reason := why
	var dates := {"festival":"festival_until","elders":"elders_until","designate":"nomination_until","adopt":"nomination_until"}
	var deadline := int(data.clan.get(dates.get(key,""),0))
	if dates.has(key) and deadline>int(data.month) and not reason.is_empty():
		reason+=" Next review in "+preload("res://ui/campaign_date.gd").month_deadline(deadline,app.state)+"."
	var button := _button(parent,caption+("  ·  %d g" % cost if cost>0 else ""),_execute.bind(key,target),reason,tip)
	button.name=key

func _succession() -> void:
	var options: Array = data.heirs
	var titles := []
	for id in options:
		var p: Dictionary=data.people[id]
		var link := "Adopted" if p.has("adopted_by") else "Child" if p.direct else "Collateral"
		titles.append("%s   ·   Age %d   ·   %s" % [p.name,p.age,link])
	_text(section,"Line of succession",19,Ink.GOLD,true)
	var line := _row(section)
	var pick := _choice(line,"Successor",options,titles)
	if not pick.is_empty():
		var person: Dictionary = data.people[pick]
		_action(line,"designate","Confirm heir",pick,person.blocked.designate,"Confirm for 15 gold. The council cannot change its choice for 12 months.")
		_text(section,"ADM %d   ·   DIP %d   ·   MIL %d     %s" % [person.skills.administrative,person.skills.diplomatic,person.skills.military,
			"Confirmed by council" if data.clan.get("designated","")==pick else "A minor rules through a regent until age 16." if int(person.age)<16 else "Adult successor"],14,Ink.MUTED)
	else:
		_text(line,"No living successors. The council will find a collateral heir at a cost of 24 legitimacy and 8 stability.")
	if data.clan.has("regent"):
		var keys: Array = data.regents
		var names := []
		for key in keys:
			var p: Dictionary=data.people[key]
			names.append("%s   ·   A %d   D %d   M %d" % [p.name,p.skills.administrative,p.skills.diplomatic,p.skills.military])
		var panel := _row(section)
		var official := _choice(panel,"Regent",keys,names)
		if not official.is_empty():
			_action(panel,"regent","Appoint regent",official,data.people[official].blocked.regent)
		else: _text(panel,"The council acts until an adult regent is available.")
	var actions := _row(section)
	_action(actions,"adopt","Adopt heir","",data.locked.adopt,"Adopt a ten-year-old and confirm them as heir. One adoption per ruler.")
	_action(actions,"abdicate","Retire",str(data.household.heir),data.locked.abdicate,"Pass the seal to the adult heir without losing legitimacy.")
	if not data.clan.has("regent"):
		_text(section,"A direct heir costs 4 legitimacy on succession. A confirmed branch heir costs 7. An unconfirmed branch heir costs 13 and 3 stability.",14,Ink.MUTED)

func _education() -> void:
	if data.clan.has("student"):
		_text(section,_name(str(data.clan.student)),21,Ink.GOLD,true)
		var left := int(data.clan.graduation-data.month)
		_text(section,"%s training   ·   %d months left" % [str(data.clan.education).capitalize(),left])
		var progress := ProgressBar.new()
		progress.value = 100.0*(12-left)/12.0
		section.add_child(progress)
		_text(section,"Graduates in "+preload("res://ui/campaign_date.gd").month_deadline(int(data.clan.graduation),app.state)+" with +1 skill.",15,Ink.MUTED)
		return
	var pupils := []
	var names := []
	for id in [data.household.ruler]+data.heirs:
		var p: Dictionary = data.people.get(id,{})
		if p.is_empty() or p.age>=16: continue
		pupils.append(id)
		names.append("%s   ·   Age %d   ·   %d/2 courses" % [p.name,p.age,p.get("lessons",0)])
	_text(section,"A tutor for the household",19,Ink.GOLD,true)
	var pick:=_choice(section,"Student",pupils,names)
	if pick.is_empty():
		_text(section,"Your ruler and all current successors are 16 or older. Training is available to younger members of the line.")
		return
	var student: Dictionary = data.people[pick]
	var options:=_row(section)
	for skill: String in FIELDS:
		var why: String = student.blocked.educate if student.skills[skill]<6 else "This skill has reached 6."
		var btn:=_button(options,"%s %d → %d" % [skill.substr(0,3).to_upper(),student.skills[skill],mini(6,int(student.skills[skill])+1)],_execute.bind("educate",pick,skill),why,"Improve "+skill+" skill by one point for 30 gold.")
		btn.name=skill
	_text(section,"30 gold per course. Administration brings revenue, diplomacy builds prestige and military skill restores manpower each January.",14,Ink.MUTED)

func _marriages() -> void:
	var id := str(data.applicant)
	_text(section,"Arrange a match for "+_name(id) if not id.is_empty() else "Marriage ties",19,Ink.GOLD,true)
	var offers: Array=data.matches.duplicate()
	offers.sort_custom(func(a: Dictionary,b: Dictionary):
		if a.blocked.is_empty()!=b.blocked.is_empty():return a.blocked.is_empty()
		return a.opinion>b.opinion if a.opinion!=b.opinion else str(a.name)<str(b.name))
	var names: Array=[]
	var tags: Array=[]
	for dest in offers:
		tags.append(dest.tag)
		names.append("%s   ·   Opinion %+d   ·   %s" % [dest.name,dest.opinion,"Available" if dest.blocked=="" else "Pact" if dest.until>data.month else "Unavailable"])
	var pick:=_choice(section,"Match",tags,names)
	if pick.is_empty():
		_text(section,"No other clans remain.")
		return
	var target: Dictionary=offers[tags.find(pick)]
	var reason: String=target.blocked
	if pick=="local":
		_button(section,"Local marriage  ·  35 g",_execute.bind("marry",pick),reason).name="marry"
		_text(section,"No other dynasty remains. Marry into a local family to continue the line. This match grants no diplomatic pact or legitimacy.",15,Ink.MUTED)
		return
	var line:=_row(section)
	var marriage:=_button(line,"Arrange marriage  ·  35 g",_execute.bind("marry",pick),reason,"A simulated adult relative of this clan will join your household.")
	marriage.name="marry"
	_text(line,"Head of house   ·   "+target.lord,15,Ink.MUTED)
	var terms: String = "Pact until "+preload("res://ui/campaign_date.gd").month_deadline(int(target.until),app.state)+"." if int(target.until)>int(data.month) else reason
	_text(section,terms if not terms.is_empty() else "+3 legitimacy. A relative from this house will join your court.",15,Ink.GOLD)
	_text(section,"Ties last ten years and add 2 opinion each January. War ends the pact and costs both houses 5 legitimacy.",14,Ink.MUTED)

func _legacy() -> void:
	var income: Dictionary=data.income
	_text(section,"Annual household benefits",19,Ink.GOLD,true)
	_text(section,"%d gold   ·   %d prestige   ·   Up to %d manpower   ·   %d RP   ·   %d renown" % [income.gold,income.prestige,income.manpower,income.research,income.renown])
	_text(section,str(data.clan.origin)+"   ·   "+data.origin_effect+" Included above.",14,Ink.MUTED)
	var actions := _row(section,5)
	var labels := ["+20 gold","+2 prestige","+300 manpower"]
	if data.clan.has("legacy"):
		_action(actions,"elders","Convene elders","",data.locked.elders,"Spend 20 renown for up to +3 stability. Once every five years.")
		_text(actions,str(data.clan.legacy).capitalize()+" legacy   ·   "+labels[FIELDS.find(data.clan.legacy)]+"/year",15,Ink.GOLD)
	else:
		for i in 3:
			var legacy := _button(actions,labels[i],_execute.bind("legacy",FIELDS[i]),str(data.locked.legacy),"Spend 30 renown for this annual benefit. The choice is permanent.")
			legacy.name=FIELDS[i]
	var festival := _row(section)
	_action(festival,"festival","Hold festival","",data.locked.festival,"+12 legitimacy and +2 prestige. Once every 36 months.")
	_text(festival,"+12 legitimacy and +2 prestige",15,Ink.MUTED)
	_text(section,"Every January, legitimacy of 80 or more grants 1 stability. Below 40, the realm loses 3 stability.",14,Ink.MUTED)

func _history() -> void:
	var items: Array=data.clan.journal.duplicate()
	items.reverse()
	for e in items:
		var row:=_row(slot,14)
		_image(row,Art.scene(int(e.art)),151,52)
		var label:=_column(row)
		_text(label,_date(int(e.month)),14,Ink.GOLD)
		_text(label,e.text)
