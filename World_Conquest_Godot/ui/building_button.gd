extends Button

const POSITIVE := Color("#b7ec80")
const NEGATIVE := Color("#ff9386")
const GOODS := {
	"Farm": "Food", "Mine": "Iron", "Smithy": "Tools", "Weavery": "Cloth",
	"Paper Mill": "Paper", "Porcelain Kiln": "Porcelain", "Luxury Weavery": "Fine cloth",
	"Glassworks": "Glass", "Jeweler": "Jewelry", "Wineyard": "Wine",
}

var building: String
var get_preview: Callable


func _make_custom_tooltip(_text: String) -> Object:
	var panel := VBoxContainer.new()
	panel.custom_minimum_size.x = 295
	var view: Dictionary = get_preview.call(building)
	if view.is_empty():
		_line(panel, building)
		_line(panel, "Select a province to see construction details.")
		return panel

	_line(panel, "%s · Level %d" % [building, view.level])
	if building == "Harbor":
		_line(panel, "%.2f gold · %d days · %d/10" % [view.cost,view.days,mini(10,int(view.level))])
		_line(panel, "Monthly catch  %.2f fish · %.2f pearls" % [view.goods.fish,view.goods.pearls])
		_line(panel, "At full authority in normal weather. Crew pay is included in upkeep.")
	else:
		_line(panel, "%.2f gold · %d days · %d %s workers" % [view.cost, view.days, view.workers, view.workforce])
	var net := float(view.net)
	var net_color := POSITIVE if net > 0 else NEGATIVE if net < 0 else Color.WHITE
	_line(panel, "Local net per month  %+.2f gold" % net, net_color)
	_line(panel, "Monthly value +%.2f · Upkeep +%.2f" % [view.gross, view.upkeep])
	if GOODS.has(building):
		_line(panel, "Associated good  " + GOODS[building])
	if building == "Mine" and view.trade_good not in ["", "none"]:
		_line(panel, "Province trade good  " + str(view.trade_good).capitalize())
	if building == "Farm":
		_line(panel, "+1 daily army provisions")
	if building == "Fort":
		_line(panel, "Defends the province during a siege.")
	if building == "Courthouse":
		_line(panel, "Raises administrative capacity and local authority.")
	if float(view.army_capacity) > 0:
		_line(panel, "+%d national army capacity" % int(view.army_capacity))
	if float(view.export_capacity) > 0:
		_line(panel, "+%.2f market export capacity · trade income varies by route" % view.export_capacity)
	if float(view.craft_bonus) > 0:
		_line(panel, "+%.2f percentage points of craft trade bonus before the regional cap." % view.craft_bonus)
	var allowed := bool(view.can_build)
	_line(panel, "Can build here" if allowed else "Cannot build here · " + str(view.reason), POSITIVE if allowed else NEGATIVE)
	var removal := str(view.get("removal_blocker", ""))
	if removal.is_empty():
		_line(panel, "Right-click to remove a completed level.")
	else:
		_line(panel, "Cannot remove · " + removal, NEGATIVE)
	return panel


func _line(panel: VBoxContainer, title: String, color := Color.WHITE) -> void:
	var label := Label.new()
	label.text = title
	label.custom_minimum_size.x = 295
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_color_override("font_color", color)
	panel.add_child(label)
