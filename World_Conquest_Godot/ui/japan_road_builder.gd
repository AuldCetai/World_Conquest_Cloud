extends Button
## One State building tile; quotes and purchases stay in the shared native API.
const Native = preload("res://ui/native_campaign.gd")
var app: Control
var offer: Dictionary = {}
var category_visible := true
var _resource_shortage := false
var _at_cap := false
var _icon_token := ""

func setup(host: Control) -> void:
	app = host
	name = "UpgradeRoad"
	clip_text = true
	text = "Road"
	set_meta("japan_index", 100)
	custom_minimum_size = Vector2(86,58)
	size_flags_horizontal = SIZE_EXPAND_FILL
	expand_icon = true
	icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
	vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
	add_theme_font_size_override("font_size",12)
	add_theme_constant_override("icon_max_width",34)
	add_theme_constant_override("h_separation",1)
	add_theme_color_override("icon_disabled_color",Color.WHITE)
	pressed.connect(_purchase)

func sync() -> void:
	var province: Dictionary = app._province_inspector._last_view.get("province",{})
	if not category_visible or app.selected_province.is_empty() or not app._province_inspector.buildings_selected() or province.get("owner","") != app.state.get("player_tag","") or province.get("impassable",false):
		hide()
		return
	offer = Native.invoke("road_quote", {"province":app.selected_province})
	visible = bool(offer.get("ok",false))
	if not visible: return
	var current := int(offer.level)
	var entry: Dictionary = offer.tiers[current]
	var token: String = "highway" if current==2 else "post" if current==1 else "stone" if entry.name=="Stone Road" else "dirt"
	if token != _icon_token or icon == null:
		_icon_token = token
		icon = app._texture("res://Assets/ui/roads/"+token+".png")
	disabled = not offer.get("can_upgrade",false)
	var shortage: bool = disabled and str(offer.get("reason","")).begins_with("Insufficient gold")
	if shortage != _resource_shortage or _at_cap != (current==2):
		_at_cap=current==2
		_resource_shortage = shortage
		queue_redraw()
	tooltip_text = "Current: %s\n%s\nRoads cannot be removed. Base roads become stone automatically at 6 development." % [entry.name,_effects(entry)]
	if current<2:
		var next: Dictionary = offer.tiers[int(offer.next_level)]
		tooltip_text += "\n\nNext: %s\nOne-time cost %.2f gold\n%s" % [next.name,next.cost,_effects(next)]
	else:
		tooltip_text += "\n\nMaximum road level reached."
	tooltip_text += "\nMovement averages both endpoint grades. Trade scales with route coverage."
	if disabled: tooltip_text += "\n"+str(offer.reason)

func _effects(entry: Dictionary) -> String:
	return "Upkeep %.2f gold/month\nMarch speed +%d%% | Supply %d%% | Trade +%d%%" % [entry.upkeep,entry.speed_percent,entry.supply_percent,entry.trade_percent]

func _draw() -> void:
	if _at_cap:
		draw_style_box(preload("res://ui/imperial_controls.gd").plate("57a75255","71965a",0,4),Rect2(Vector2.ZERO,size))
	elif _resource_shortage:
		var box := StyleBoxFlat.new()
		box.bg_color = Color(1,.26,.25,.20)
		box.set_corner_radius_all(4)
		draw_style_box(box,Rect2(Vector2.ZERO,size))

func _purchase() -> void:
	var province: String = app.selected_province
	var generation: int = app._campaign_generation
	var requested := int(offer.get("next_level",0))
	app._after_day(self,func():
		if generation != app._campaign_generation or province != app.selected_province: return
		var current := Native.invoke("road_quote",{"province":province})
		if not current.get("can_upgrade",false) or current.next_level != requested:
			sync()
			return
		app._act("upgrade_road",{"province":province,"level":requested}))
