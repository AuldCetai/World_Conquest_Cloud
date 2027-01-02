extends VBoxContainer
## A single bilateral editor. Monthly amounts use a fixed treaty duration.
const Style = preload("res://ui/economy_style.gd")
const Native = preload("res://ui/native_campaign.gd")
var widgets: Dictionary = {}
var result: Dictionary
var host: Control
var target: String
var message: Label
var _syncing := false
var _draft_key := ""
var _committed := false

func configure(app: Control, opponent: String, data: Dictionary, dialog: AcceptDialog) -> void:
	name = "PeaceOfferBuilder"
	theme=Style.make_theme()
	for kind: String in ["Label","Button","CheckBox","LineEdit","SpinBox"]:
		for state: String in ["font_color","font_hover_color","font_pressed_color","font_focus_color"]:theme.set_color(state,kind,Color("#fff5dc"))
		theme.set_font_size("font_size",kind,16)
		theme.set_font("font",kind,ThemeDB.fallback_font)
	add_theme_constant_override("separation",10)
	host = app; target = opponent; result = data
	var war_id: String=""
	for war: Dictionary in host.state.military.wars:
		if (war.a==host.state.player_tag and war.b==target) or (war.b==host.state.player_tag and war.a==target):war_id=str(war.get("declaration_id",war.get("start_day",0)))
	_draft_key=str(host._campaign_generation)+":"+target+":"+war_id
	tree_exiting.connect(_remember)
	var columns := HBoxContainer.new()
	columns.add_theme_constant_override("separation", 20)
	add_child(columns)
	for payer: String in [target, str(host.state.player_tag)]:
		var side := VBoxContainer.new()
		side.custom_minimum_size = Vector2(350, 0)
		side.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		columns.add_child(side)
		var heading:=Style.panel("header");side.add_child(heading)
		heading.add_child(Style.label("Demands" if payer == target else "Concessions",23,Style.GOLD,true))
		_paper_label(side,str(host.state.countries.get(payer, {}).get("name", payer)))
		var scroll := ScrollContainer.new()
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
		scroll.custom_minimum_size = Vector2(350, 280)
		scroll.size_flags_vertical = Control.SIZE_EXPAND_FILL
		side.add_child(scroll)
		var list := VBoxContainer.new()
		list.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(list)
		var fields := {"provinces": {}, "return_cores": {}, "liberate": [], "release_subjects": {}}
		widgets[payer] = fields
		var payments:=_section(list,"Treasury & payments",true)
		for field: String in ["gold", "reparations"]:
			var row := HBoxContainer.new()
			payments.add_child(row)
			var label: Label = host._label(row, "Gold" if field == "gold" else "Gold / month")
			label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			var spin := SpinBox.new()
			spin.name = field.capitalize().replace(" ", "")
			spin.step = 1
			spin.tooltip_text = "Available treasury, reserving the first monthly payment" if field == "gold" else "Available monthly net income after outgoing payments, tribute and leader upkeep; also limited by treasury"
			row.add_child(spin); fields[field] = spin
			host._button(row, "Max", func(): spin.value = spin.max_value)
			spin.value_changed.connect(func(_value): _sync_limits(payer))
		_paper_label(list,"Monthly payments: %d months" % int(result.limits[payer].payment_months))
		var receiver: String = host.state.player_tag if payer == target else target
		var maps := CheckBox.new()
		maps.name = "DemandMaps"
		maps.text = "Demand Maps - 10 war score"
		maps.tooltip_text = "The conceding country shares every explored land and water location with the receiving country. Removes Terra Incognita permanently; Fog of War and hidden armies remain. Includes remembered ownership, not ongoing vision."
		_section(list,"Maps").add_child(maps); fields.demand_maps = maps
		var mandate := CheckBox.new()
		mandate.name="TakeMandate"
		mandate.text="Take the Mandate of Heaven - 90 war score"
		mandate.tooltip_text="Requires Mandate access, a Take the Mandate war and control of the current Emperor's capital. Transfers the title to your ruler; imperial reforms reset and Mandate becomes 75."
		mandate.visible=str(host.state.get("mandate",{}).get("holder",""))==payer
		_section(list,"Imperial demands").add_child(mandate);fields.take_mandate=mandate
		var tributary := CheckBox.new()
		tributary.name = "BecomeTributary"
		tributary.text = "Become a tributary — 90 war score"
		tributary.tooltip_text = "The conceding country becomes a tributary of the receiving country. Pays 25% more tribute than a vassal; joins defensive wars only. Both parties must be independent."
		tributary.disabled = not str(host.state.countries.get(payer, {}).get("overlord", "")).is_empty() or not str(host.state.countries.get(receiver, {}).get("overlord", "")).is_empty()
		var subjects:=_section(list,"Subject demands")
		subjects.add_child(tributary); fields.tributary = tributary
		var vassal:=CheckBox.new();vassal.name="Vassalization";vassal.text="Vassalization - 90 war score"
		vassal.tooltip_text="The conceding independent nation becomes the proposer's vassal. Existing subjects cannot be vassalized."
		vassal.disabled=tributary.disabled;subjects.add_child(vassal);fields.vassalization=vassal
		tributary.toggled.connect(func(on: bool):if on:vassal.button_pressed=false)
		vassal.toggled.connect(func(on: bool):if on:tributary.button_pressed=false)
		for tag: String in result.get("subjects", {}).get(payer, {}):
			var spec: Dictionary = result.subjects[payer][tag]
			var release := CheckBox.new()
			release.text = "Release %s — %.1f war score" % [host.state.countries.get(tag, {}).get("name", tag), spec.cost]
			release.tooltip_text = "Release this subject as an independent country. Cost: 2 per development, minimum 10 and maximum 90."
			release.clip_text = true
			fields.release_subjects[tag] = release; subjects.add_child(release)
		var provinces:=_section(list,"Provinces",true)
		for id: String in host.state.territory_owner:
			if host.state.territory_owner[id] != payer or host.map_catalog.provinces[id].water: continue
			if host.state.territory_controller[id] != receiver and not (payer == target and result.get("unconditional", false)): continue
			var check := CheckBox.new()
			check.text = host.map_catalog.provinces[id].name
			check.clip_text = true
			check.tooltip_text = check.text
			fields.provinces[id] = check; provinces.add_child(check)
		var cores: Dictionary = result.get("opponent_cores" if payer == target else "player_cores", {})
		var reconquest:=_section(list,"Reconquest & liberation")
		for tag: String in cores.get("returns", {}):
			var check := CheckBox.new()
			check.text = "Return cores to " + str(host.state.countries.get(tag, {}).get("name", tag))
			check.clip_text = true; check.tooltip_text = check.text
			fields.return_cores[tag] = check; reconquest.add_child(check)
		if not cores.get("dormant", {}).is_empty():
			var check := CheckBox.new()
			check.text = "Release eligible nations"
			fields.release_all = check; fields.liberate = cores.dormant.keys(); reconquest.add_child(check)
		_sync_limits(payer)
	_restore_draft()
	for payer: String in widgets:
		var fields: Dictionary=widgets[payer]
		for key: String in ["gold","reparations"]:fields[key].value_changed.connect(func(_value: float):_remember())
		for key: String in ["tributary","vassalization","demand_maps","take_mandate"]:fields[key].toggled.connect(func(_on: bool):_remember())
		for key: String in ["provinces","return_cores","release_subjects"]:
			for id: String in fields[key]:fields[key][id].toggled.connect(func(_on: bool):_remember())
		if fields.has("release_all"):fields.release_all.toggled.connect(func(_on: bool):_remember())
	message = _paper_label(self,"730-day truce")
	message.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	var actions := HBoxContainer.new()
	add_child(actions)
	host._button(actions, "Preview Terms", func():
		var preview := Native.invoke("peace_preview", {"offer": prepare()})
		message.text = str(preview.get("explanation", preview.get("message", ""))))
	host._button(actions, "Send Terms", func():
		var commit := Native.invoke("peace_commit", {"offer": prepare()})
		message.text = str(commit.get("message", commit.get("explanation", "")))
		if commit.get("ok", false):
			_committed=true
			var drafts: Dictionary=host.get_meta("peace_drafts",{});drafts.erase(_draft_key);host.set_meta("peace_drafts",drafts)
			host._render_state(Native.invoke("snapshot"))
			host._peace_completed(target)
			dialog.queue_free())

func _sync_limits(payer: String) -> void:
	if _syncing: return
	_syncing = true
	var fields: Dictionary = widgets[payer]
	var limits: Dictionary = result.limits[payer]
	fields.gold.max_value = maxf(0, float(limits.max_gold) - fields.reparations.value)
	fields.reparations.max_value = maxf(0, minf(float(limits.max_reparations), float(limits.max_gold) - fields.gold.value))
	_syncing = false

func prepare() -> Dictionary:
	var offer: Dictionary = result.offer.duplicate(true)
	offer.truce_days = 730
	for payer: String in widgets:
		var terms: Dictionary = offer.concessions[payer]
		var fields: Dictionary = widgets[payer]
		terms.gold = int(fields.gold.value)
		terms.reparations = int(fields.reparations.value)
		terms.months = int(result.limits[payer].payment_months) if terms.reparations > 0 else 0
		terms.tributary = fields.tributary.button_pressed
		terms.vassalization=fields.vassalization.button_pressed
		terms.demand_maps = fields.demand_maps.button_pressed
		terms.take_mandate = fields.take_mandate.button_pressed
		terms.liberate=[]
		for key: String in ["provinces", "return_cores", "release_subjects"]:
			terms[key]=[]
			for selected: String in fields[key]:
				if fields[key][selected].button_pressed: terms[key].append(selected)
		if fields.has("release_all") and fields.release_all.button_pressed: terms.liberate = fields.liberate
	return offer

func _section(parent: Control, title: String, expanded := false) -> VBoxContainer:
	var panel:=Style.panel("field");parent.add_child(panel)
	var column:=VBoxContainer.new();panel.add_child(column)
	var toggle:=Button.new();toggle.text=title;toggle.toggle_mode=true;toggle.button_pressed=expanded
	toggle.alignment=HORIZONTAL_ALIGNMENT_LEFT;toggle.add_theme_color_override("font_color",Color.WHITE)
	column.add_child(toggle)
	var body:=VBoxContainer.new();column.add_child(body);body.visible=expanded
	toggle.toggled.connect(func(open: bool):body.visible=open)
	return body

func _remember() -> void:
	if _committed or not is_instance_valid(host) or widgets.is_empty():return
	var drafts: Dictionary=host.get_meta("peace_drafts",{})
	drafts[_draft_key]=prepare().duplicate(true)
	host.set_meta("peace_drafts",drafts)

func _restore_draft() -> void:
	var draft: Dictionary=host.get_meta("peace_drafts",{}).get(_draft_key,{})
	for payer: String in widgets:
		var terms: Dictionary=draft.get("concessions",{}).get(payer,{})
		var fields: Dictionary=widgets[payer]
		for key: String in ["gold","reparations"]:fields[key].value=float(terms.get(key,0))
		for key: String in ["tributary","vassalization","demand_maps","take_mandate"]:fields[key].button_pressed=bool(terms.get(key,false)) and not fields[key].disabled
		for key: String in ["provinces","return_cores","release_subjects"]:
			for id: String in fields[key]:fields[key][id].button_pressed=id in terms.get(key,[])
		if fields.has("release_all"):fields.release_all.button_pressed=not terms.get("liberate",[]).is_empty()
		_sync_limits(payer)

func _paper_label(parent: Control, caption: String) -> Label:
	var label: Label=host._label(parent,caption)
	label.add_theme_color_override("font_color",Color("#302d29"))
	label.add_theme_color_override("font_shadow_color",Color.TRANSPARENT)
	return label
