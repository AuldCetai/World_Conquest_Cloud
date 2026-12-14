extends VBoxContainer
## Sidebar-only road purchases. The native quote remains authoritative.
const Native = preload("res://ui/native_campaign.gd")
const Icons = preload("res://ui/japan_building_icons.gd")
var app: Control
var heading := Label.new()
var buttons: Array[Button] = []
var offer: Dictionary = {}

func setup(host: Control) -> void:
	app = host
	name = "RoadBuilder"
	add_child(heading)
	heading.name = "CurrentRoadGrade"
	heading.mouse_filter = MOUSE_FILTER_STOP
	var row := HBoxContainer.new()
	add_child(row)
	for tier in [1,2]:
		var button := Button.new()
		button.name = "RoadTier%d" % tier
		button.text = ["Post Road", "Imperial Highway"][tier-1]
		button.icon = Icons.texture("Road")
		button.expand_icon = true
		button.add_theme_constant_override("icon_max_width",40)
		button.add_theme_font_size_override("font_size",13)
		button.add_theme_color_override("font_disabled_color",Color("#dfcfaf"))
		button.add_theme_color_override("icon_disabled_color",Color.WHITE)
		button.custom_minimum_size = Vector2(160,60)
		button.size_flags_horizontal = SIZE_EXPAND_FILL
		button.pressed.connect(_purchase.bind(tier))
		row.add_child(button)
		buttons.append(button)

func sync() -> void:
	visible = not app.selected_province.is_empty() and app._province_inspector.buildings_selected()
	if not visible: return
	offer = Native.invoke("road_quote", {"province":app.selected_province})
	visible = offer.get("ok",false)
	if not visible: return
	var current := int(offer.level)
	heading.text = "Roads: %s" % offer.tiers[current].name
	heading.tooltip_text = "All intercity road sections in this province share this grade.\nBase roads become stone automatically at 6 development. Roads cannot be removed.\nCurrent upkeep %.2f gold/month." % float(offer.upkeep)
	for n in 2:
		var tier := n+1
		var button := buttons[n]
		var entry: Dictionary = offer.tiers[tier]
		button.disabled = tier != int(offer.next_level) or not offer.get("can_upgrade",false)
		button.text = "%s%s" % [entry.name," (built)" if tier<=current else ""]
		button.tooltip_text = "%s\nOne-time cost %.2f gold; upkeep %.2f gold/month.\nMarch speed +%d%%; supply %d%%; trade +%d%%.\nMovement averages both endpoint grades. Trade scales with route coverage.\nCapital supply also depends on distance/control. Roads cannot be removed." % [entry.name,entry.cost,entry.upkeep,entry.speed_percent,entry.supply_percent,entry.trade_percent]
		if tier>current and tier!=int(offer.next_level): button.tooltip_text += "\nBuild the previous grade first."
		elif button.disabled and tier>current: button.tooltip_text += "\n"+str(offer.reason)

func _purchase(tier: int) -> void:
	var province: String = app.selected_province
	var generation: int = app._campaign_generation
	app._after_day(self,func():
		if generation != app._campaign_generation or province != app.selected_province: return
		var current := Native.invoke("road_quote",{"province":province})
		if not current.get("can_upgrade",false) or current.next_level != tier:
			sync()
			return
		app._act("upgrade_road",{"province":province,"level":tier}))
