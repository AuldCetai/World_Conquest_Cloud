extends RefCounted
## A single vertically scrollable reading order for both event text and decisions.
## The host owns the dialog, its lifetime and all native state changes.
const Ink = preload("res://ui/title_style.gd")
const ART := "res://Assets/backgrounds/japan_events.png"
const CHAIN_ART := "res://Assets/backgrounds/japan_chains.png"
const CHAINS := ["HIST_SHOGUN","HIST_PORTUGUESE","HIST_UNIFICATION","WAR_SUPPLY","NOB_SUCCESSION","ECO_MARKET","POP_RELIEF","REL_IKKO","TEC_GUNSMITH","TEC_SILVER","DIP_HOSTAGE","DIP_MEDIATION"]
const CATEGORIES := ["historical", "military", "nobility", "economy", "population", "religion", "technology", "disaster", "diplomacy"]
const POSITIVE := Color("#a7dca4")
const NEGATIVE := Color("#ffaea0")
const RULE := Color("#726342")

# This dialog owns a separate viewport. Speed keys change the pending clock
# only. Consume presses, repeats and releases before Godot can accept a choice.
class EventPlayback extends Label:
	const Keys = preload("res://ui/keybindings.gd")
	var host: Control
	var compact := false

	func install(controller: Control, narrow: bool) -> void:
		host = controller
		compact = narrow
		name = "AfterEventStatus"
		mouse_filter = Control.MOUSE_FILTER_PASS
		add_theme_color_override("font_color",Color("#f9e3ad"))
		add_theme_font_size_override("font_size",14)
		add_theme_stylebox_override("normal",preload("res://ui/title_style.gd").plate("#0a1b19ec","#a17d41",1,5))
		_refresh()

	func _refresh() -> void:
		var action := "Resume" if host._resume_after_event else "Stay paused"
		var key := Keys.caption("pause")
		text = "%s  ·  Speed %d" % [action,host._clock_level]
		if not compact: text = "After events   ·   "+text+"     ["+key+"]   [1–5]"
		tooltip_text = "After all pending decisions, %s at speed %d.\n%s toggles automatic resumption. Free number keys 1–5 set the speed.\nThe campaign stays paused while deciding." % [action.to_lower(),host._clock_level,key]

	func _input(event: InputEvent) -> void:
		if not event is InputEventKey or not is_visible_in_tree() or host.event_dialog != get_window(): return
		var focused := get_viewport().gui_get_focus_owner()
		if focused is LineEdit or focused is TextEdit: return
		var pause := Keys.code_for(event)==Keys.code("pause")
		var level := Keys.speed_level(event)
		if not pause and level==0: return
		get_viewport().set_input_as_handled()
		if not event.pressed or event.echo: return
		if pause:
			host._resume_after_event = not host._resume_after_event
		else:
			host._set_clock_level(level)
		_refresh()

static func _copy(parent: Control, content: String, px: int, color: Color, heading: bool = false) -> Label:
	var label := Ink.label(parent,content,px,color,heading)
	label.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label

static func _rule(parent: Control) -> void:
	var line := ColorRect.new()
	line.color = RULE
	line.custom_minimum_size = Vector2(1,1)
	line.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	line.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	line.mouse_filter = Control.MOUSE_FILTER_IGNORE
	parent.add_child(line)

static func _art(parent: Control, category: String, narrow: bool, chain: String, shiba: int = -1, court: int = -1, regional: int = -1) -> void:
	var index := CHAINS.find(chain)
	var columns := 4 if index>=0 else 3
	var path := CHAIN_ART if index>=0 else ART
	var rows := 3
	var inset := 3
	if (shiba >= 0 and shiba < 20) or (court >= 0 and court < 12):
		var series := "court" if court >= 0 and court < 12 else "shiba"
		var art := court if series == "court" else shiba
		path = "res://Assets/backgrounds/japan_%s_%d.png" % [series, floori(art/4.0)]
		index = art % 4
		columns = 2
		rows = 2
		inset = 6
	if regional>=0 and regional<36:
		path = "res://Assets/backgrounds/frontier_events_%d.png" % floori(regional/9.0)
		index = regional % 9
		columns = 3
		rows = 3
		inset = 6
	var sheet := load(path) as Texture2D if ResourceLoader.exists(path) else null
	if sheet == null:
		var source := Image.load_from_file(ProjectSettings.globalize_path(path))
		if source == null or source.is_empty(): return
		sheet = ImageTexture.create_from_image(source)
	if index<0: index = maxi(0,CATEGORIES.find(category))
	var cell := Vector2(sheet.get_size())/Vector2(columns,rows)
	var tile := AtlasTexture.new()
	tile.atlas = sheet
	tile.region = Rect2((Vector2(index % columns, floori(float(index)/columns))*cell).round(),cell.floor()).grow(-inset)
	tile.filter_clip = true
	var frame := PanelContainer.new()
	frame.add_theme_stylebox_override("panel",Ink.plate("#0b1612","#bc9656",1,4))
	frame.name="EventArtworkFrame"
	frame.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	frame.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	parent.add_child(frame)
	var picture := TextureRect.new()
	picture.name = "EventArt"
	picture.texture = tile
	picture.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	picture.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	picture.custom_minimum_size = Vector2(0,190 if narrow else 240)
	picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	frame.add_child(picture)

static func _effects(parent: Control, effects: Array, notes: PackedStringArray) -> void:
	for effect: Dictionary in effects:
		var text := str(effect.get("text_en",""))
		if text.is_empty(): continue
		var color := Ink.IVORY
		match str(effect.get("tone","")):
			"positive": color = POSITIVE
			"negative": color = NEGATIVE
		_copy(parent,text,16,color)
		notes.append(text)

static func _choice(host: Control, parent: Control, option: Dictionary, index: int) -> Button:
	var active := bool(option.get("enabled",true))
	var title := str(option.get("label",""))
	var notes := PackedStringArray()
	var card := PanelContainer.new()
	card.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	card.size_flags_vertical = Control.SIZE_EXPAND_FILL
	card.add_theme_stylebox_override("panel",StyleBoxEmpty.new())
	parent.add_child(card)
	# Measure the visible wrapping labels using the container. A single native
	# button underneath covers the full card, including the empty padding.
	var button := Button.new()
	button.name = "Choice" + str(index)
	button.accessibility_name = title
	button.disabled = not active
	button.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND if active else Control.CURSOR_ARROW
	button.pressed.connect(host._event_answer.bind(index))
	card.add_child(button)
	var inset := MarginContainer.new()
	inset.mouse_behavior_recursive = Control.MOUSE_BEHAVIOR_DISABLED
	inset.add_theme_constant_override("margin_top",14)
	inset.add_theme_constant_override("margin_bottom",14)
	inset.add_theme_constant_override("margin_left",16)
	inset.add_theme_constant_override("margin_right",16)
	card.add_child(inset)
	var body := VBoxContainer.new()
	body.add_theme_constant_override("separation",6)
	inset.add_child(body)
	var heading := HBoxContainer.new()
	heading.add_theme_constant_override("separation",12)
	body.add_child(heading)
	var badge := Ink.label(heading,String.chr(65+index),16,Ink.GOLD if active else Ink.MUTED,true)
	badge.add_theme_stylebox_override("normal",Ink.plate("#0c1a17","#907546" if active else "#495348",1,3))
	badge.custom_minimum_size.x = 29
	badge.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	badge.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_copy(heading,title,18,Ink.IVORY if active else Ink.MUTED,true)
	_rule(body)
	if not active:
		var reason := str(option.get("reason",""))
		if reason.is_empty(): reason = "Requirements not met."
		_copy(body,reason,16,NEGATIVE)
		notes.append(reason)
		button.tooltip_text = reason
	_effects(body,option.get("effects",[]),notes)
	for roll: Dictionary in option.get("random_outcomes",[]):
		var odds := "%d%%" % int(roll.get("chance_pct",0))
		var group := HBoxContainer.new()
		group.add_theme_constant_override("separation",8)
		body.add_child(group)
		var chance := Ink.label(group,odds,16,Ink.GOLD)
		chance.custom_minimum_size.x = 42
		chance.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		var outcome := VBoxContainer.new()
		outcome.add_theme_constant_override("separation",2)
		outcome.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		group.add_child(outcome)
		var result := str(roll.get("text_en",""))
		if not result.is_empty(): _copy(outcome,result,16,Ink.IVORY)
		notes.append(odds + " " + result)
		_effects(outcome,roll.get("effects",[]),notes)
	var next: Variant = option.get("followup")
	if next is Dictionary and not next.is_empty():
		var follow := "Follow-up in %d months  ·  %d%%" % [int(next.get("delay_months",0)),int(next.get("chance_pct",0))]
		var foot := _copy(body,follow,16,Ink.GOLD)
		foot.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
		notes.append(follow)
	button.tooltip_text = "\n".join(notes)
	button.accessibility_description = "\n".join(notes)
	return button

static func populate(host: Control, dialog: AcceptDialog, item: Dictionary, _clock: Control = null) -> void:
	var available := host.get_window().get_visible_rect().size
	var choices: Array = item.get("options",[])
	var outcome: bool = item.get("type","") == "jp_outcome"
	var width := mini(928,maxi(280,int(available.x)-46))
	var narrow := width<795
	var preferred_height := 382 if outcome and not narrow else 552
	if not narrow and not outcome and str(item.get("description","")).length() < 285:
		preferred_height = 458
		for option: Dictionary in choices:
			if option.get("effects",[]).size()>2 or not option.get("enabled",true) or option.get("followup"):
				preferred_height = 552
	# Leave room for the probability breakdown while keeping ordinary events compact.
	for option: Dictionary in choices:
		if choices.size()>2 or not option.get("random_outcomes",[]).is_empty():
			preferred_height = 632
			break
	if item.get("island_art",false): preferred_height = 728 if narrow else 500
	if item.has("offer_art"): preferred_height = 816 if narrow else 568
	preferred_height += 180 # Wide artwork now precedes the objective and choices.
	var height := mini(preferred_height,maxi(180,int(available.y)-58))
	dialog.borderless = true
	dialog.wrap_controls = false
	dialog.dialog_hide_on_ok = false
	dialog.dialog_close_on_escape = true
	dialog.get_ok_button().hide()
	dialog.title = str(item.get("title",""))
	dialog.theme = Ink.make()
	dialog.theme.set_color("font_color","TooltipLabel",Color.WHITE)
	dialog.theme.set_stylebox("panel","AcceptDialog",Ink.plate("#0d1d19","#ca9e55",2,18))
	var world_event := str(item.get("heading","")).to_lower().replace(" ","") == "worldevent"
	if world_event:
		dialog.transparent = true
		dialog.transparent_bg = true
		var panel := Ink.plate("#0d1d19","#00000000",0,40)
		panel.set_expand_margin_all(-12)
		panel.set_corner_radius_all(8)
		panel.shadow_color = Color(0,0,0,0.24)
		panel.shadow_size = 7
		dialog.theme.set_stylebox("panel","AcceptDialog",panel)
	dialog.theme.set_constant("buttons_separation","AcceptDialog",0)
	dialog.theme.set_stylebox("scroll","VScrollBar",Ink.plate("#112720","#313e33",1,5))
	for state in ["grabber","grabber_highlight","grabber_pressed"]:
		dialog.theme.set_stylebox(state,"VScrollBar",Ink.plate("#a48853" if state=="grabber" else "#eac67e","#112720",2,4))
	var page:=VBoxContainer.new()
	page.name="EventPage"
	page.add_theme_constant_override("separation",14)
	dialog.add_child(page)
	var scroll := ScrollContainer.new()
	scroll.name = "EventScroll"
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.follow_focus = true
	scroll.focus_mode = Control.FOCUS_ALL
	scroll.size_flags_vertical=Control.SIZE_EXPAND_FILL
	page.add_child(scroll)
	var layout := VBoxContainer.new()
	layout.name = "EventLayout"
	layout.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	layout.size_flags_vertical = Control.SIZE_EXPAND_FILL
	layout.add_theme_constant_override("separation",14)
	scroll.add_child(layout)
	var top := VBoxContainer.new()
	top.add_theme_constant_override("separation",14 if narrow else 22)
	page.add_child(top)
	page.move_child(top,0)
	var offer_art := "res://Assets/backgrounds/japan_dutch_%d.png" % clampi(int(item.get("offer_art",0)),0,2)
	if item.has("timeline_art") and ResourceLoader.exists(str(item.timeline_art)):
		var scene := TextureRect.new()
		scene.name = "TimelineEventArt"
		scene.texture = load(str(item.timeline_art))
		scene.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		scene.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		scene.custom_minimum_size = Vector2(0,190 if narrow else 240)
		scene.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		top.add_child(scene)
	elif item.has("offer_art") and ResourceLoader.exists(offer_art):
		var scene := TextureRect.new()
		scene.name = "TradeEventArt"
		scene.texture = load(offer_art)
		scene.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		scene.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		scene.custom_minimum_size = Vector2(0,190 if narrow else 240)
		scene.size_flags_vertical = Control.SIZE_SHRINK_CENTER
		top.add_child(scene)
	elif item.get("island_art",false):
		preload("res://ui/japan_trade_island.gd").art(top,0,190 if narrow else 240,item.get("settled",false))
		(top.get_child(top.get_child_count()-1) as TextureRect).stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	elif item.has("house_art"):
		var scene := TextureRect.new()
		scene.texture = preload("res://ui/japan_house_art.gd").scene(int(item.house_art))
		scene.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		scene.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		scene.custom_minimum_size=Vector2(0,190 if narrow else 240)
		scene.size_flags_vertical=Control.SIZE_SHRINK_CENTER
		top.add_child(scene)
	else:
		_art(top,str(item.get("category","historical")),narrow,str(item.get("chain","")),int(item.get("shiba_art",-1)),int(item.get("court_art",-1)),int(item.get("regional_art",-1)))
	var body := VBoxContainer.new()
	body.name="EventObjective"
	body.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	body.add_theme_constant_override("separation",9)
	layout.add_child(body)
	var meta := HBoxContainer.new()
	meta.add_theme_constant_override("separation",10)
	body.add_child(meta)
	var category := str(item.get("heading","")).to_upper()
	var place := str(item.get("place",""))
	if not place.is_empty(): category += ("   ·   " if not category.is_empty() else "") + place
	var heading := _copy(meta,category,15,Ink.GOLD)
	heading.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	if host.has_method("_set_clock_level") and host.get("event_dialog")==dialog:
		var playback := EventPlayback.new()
		playback.install(host,narrow)
		var art := top.find_children("*","TextureRect",true,false)
		if not art.is_empty():
			art.front().add_child(playback)
			playback.set_anchors_and_offsets_preset(Control.PRESET_BOTTOM_LEFT)
			playback.grow_vertical = Control.GROW_DIRECTION_BEGIN
			playback.offset_left = 10
			playback.offset_bottom = -10
		else:
			meta.add_child(playback)
	var title := _copy(body,dialog.title,26 if dialog.title.length() > 30 else 29,Ink.IVORY,true)
	title.name = "EventTitle"
	_rule(body)
	var story := _copy(body,str(item.get("description","")),18,Color("#dce3d3"))
	story.name = "Story"
	story.add_theme_constant_override("line_spacing",2)
	if outcome:
		var accept := Button.new()
		accept.name = "Understood"
		accept.text = "Continue"
		accept.custom_minimum_size = Vector2(214,46)
		accept.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		accept.size_flags_vertical = Control.SIZE_EXPAND | Control.SIZE_SHRINK_END
		accept.pressed.connect(host._event_answer.bind(-1))
		layout.add_child(accept)
	else:
		var divider := HBoxContainer.new()
		divider.add_theme_constant_override("separation",12)
		layout.add_child(divider)
		_rule(divider)
		Ink.label(divider,"YOUR DECISION",14,Ink.GOLD)
		_rule(divider)
		var cards := GridContainer.new()
		cards.name = "EventChoices"
		cards.columns = 1 if narrow or choices.size()==1 else 2
		cards.size_flags_vertical = Control.SIZE_EXPAND_FILL
		cards.add_theme_constant_override("h_separation",14)
		cards.add_theme_constant_override("v_separation",12)
		layout.add_child(cards)
		for index in choices.size(): _choice(host,cards,choices[index],index)
	var ornament=preload("res://ui/event_border.gd").new()
	dialog.add_child(ornament)
	ornament.configure(dialog,world_event)
	dialog.min_size = Vector2i(width,height)
	dialog.popup_centered(dialog.min_size)
	# Opening an event while the clock is running must never select a default
	# answer. Keyboard users can page the story and tab into each valid choice.
	scroll.grab_focus()
