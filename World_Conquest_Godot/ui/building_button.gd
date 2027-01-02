extends Button

const POSITIVE := Color("#b7ec80")
const NEGATIVE := Color("#ff9386")
const GOODS := {
	"Farm": "Food", "Mine": "Iron", "Smithy": "Tools", "Weavery": "Cloth",
	"Paper Mill": "Paper", "Porcelain Kiln": "Porcelain", "Luxury Weavery": "Fine cloth",
	"Glassworks": "Glass", "Jeweler": "Jewelry", "Wineyard": "Wine", "Pasture":"Livestock", "Nitrary":"Saltpeter",
}

var building: String
var japan_only := false
var category := ""
var units: Array = []
var get_preview: Callable
var _source_icon: Texture2D
var _remembered := false
var _resource_shortage := false
var _at_cap := false
var _availability_stamp: Array = []
var _level_badge := ""
var _days_badge := ""
static var _shortage_box: StyleBoxFlat
static var _counter_box: StyleBoxFlat

func update_availability(view: Dictionary, category_visible: bool) -> void:
	var shown: bool = category_visible and bool(view.get("visible",false)) and (view.get("eligible",false) or view.get("queued",0)>0 or int(view.get("level",1))>1)
	var blocked: bool = bool(view.get("read_only",false)) or not view.get("can_build",false)
	var short: bool = not view.get("read_only",false) and view.get("availability","") == "resources"
	var queued := 0 if view.get("read_only",false) else int(view.get("queued",0))
	var level := int(view.get("built", int(view.get("level",1))-1-queued))
	var remaining := maxi(0, int(view.get("days_left",view.get("days",0))))
	var capped:=int(view.get("max_level",0))>0 and level>=int(view.max_level)
	var stamp := [shown,blocked,short,capped,level,queued,remaining if queued>0 else 0]
	if stamp==_availability_stamp: return
	_availability_stamp=stamp
	visible=shown
	disabled=blocked
	_resource_shortage=short
	_at_cap=capped
	_level_badge=str(level) if level>0 else ""
	_days_badge=str(remaining)+"d" if queued>0 else ""
	accessibility_name=building+(" · %d built"%level if level>0 else "")+(" · %d construction days remaining"%remaining if queued else "")
	queue_redraw()

func _draw() -> void:
	if _at_cap:
		draw_style_box(preload("res://ui/imperial_controls.gd").plate("57a75255","71965a",0,4),Rect2(Vector2.ZERO,size))
	elif _resource_shortage:
		if _shortage_box == null:
			_shortage_box = StyleBoxFlat.new()
			_shortage_box.bg_color=Color(1,.26,.25,.20)
			_shortage_box.set_corner_radius_all(4)
		draw_style_box(_shortage_box,Rect2(Vector2.ZERO,size))
	if _level_badge.is_empty() and _days_badge.is_empty(): return
	if _counter_box == null:
		_counter_box = preload("res://ui/imperial_controls.gd").plate("10232aef", "876e41", 0, 3)
	if not _level_badge.is_empty(): _badge(_level_badge, true)
	if not _days_badge.is_empty(): _badge(_days_badge, false)

func _badge(caption: String, left: bool) -> void:
	var font := get_theme_font("font")
	var pixels := 11 if caption.length() > 3 else 12
	var width := ceilf(font.get_string_size(caption,HORIZONTAL_ALIGNMENT_LEFT,-1,pixels).x) + 6
	var position := Vector2(3 if left else size.x-width-3,4)
	draw_style_box(_counter_box, Rect2(position,Vector2(width,17)))
	draw_string(font,position+Vector2(3,13),caption,HORIZONTAL_ALIGNMENT_LEFT,-1,pixels,
		Color("#fff2c8") if left else Color("#ffcf66"))

func set_japan_style(enabled: bool) -> void:
	if not _remembered:
		_source_icon = icon
		_remembered = true
	visible = enabled or not japan_only
	if enabled:
		icon = preload("res://ui/japan_building_icons.gd").texture(building)
		text = {"Pasture":"Pasture","Nitrary":"Nitrary","Agricultural Office":"Agric. Office","Commercial Office":"Commerce","Public Works Office":"Public Works","Artificial Island":"Trade Island","Luxury Weavery":"Silk Mill","Porcelain Kiln":"Porcelain","Wineyard":"Vineyard",
			"Training Ground":"Training","Cannon Foundry":"Foundry","Military Academy":"Mil. Academy",
			"Archery School":"Archery","Temple School":"Temple","Printing House":"Print Shop",
			"Caravan Station":"Caravans","Trade Center":"Trade Hall","Lumber Camp":"Lumber","Irrigated Rice":"Irrigation","Agricultural School":"Farm School","Fishing Port":"Fishery","Carpenter Workshop":"Carpentry"}.get(building,building)
		icon_alignment = HORIZONTAL_ALIGNMENT_CENTER
		vertical_icon_alignment = VERTICAL_ALIGNMENT_TOP
		clip_text = true
		custom_minimum_size = Vector2(86,58)
		add_theme_font_size_override("font_size",12)
		add_theme_constant_override("icon_max_width",34)
		add_theme_constant_override("h_separation",1)
	else:
		icon = _source_icon
		text = building if icon == null else ""
		icon_alignment = HORIZONTAL_ALIGNMENT_LEFT
		vertical_icon_alignment = VERTICAL_ALIGNMENT_CENTER
		custom_minimum_size = Vector2(94,32)
		remove_theme_font_size_override("font_size")
		remove_theme_constant_override("h_separation")
		add_theme_constant_override("icon_max_width",24)

func _notification(what: int) -> void:
	if what==NOTIFICATION_RESIZED and is_inside_tree() and not text.is_empty():
		var pixels:=12
		var font:=get_theme_font("font")
		while pixels>8 and font.get_string_size(text,HORIZONTAL_ALIGNMENT_LEFT,-1,pixels).x>maxf(20,size.x-10):pixels-=1
		add_theme_font_size_override("font_size",pixels)


func _make_custom_tooltip(_text: String) -> Object:
	var panel := VBoxContainer.new()
	panel.custom_minimum_size.x = 295
	var view: Dictionary = get_preview.call(building)
	if view.is_empty():
		_line(panel, building)
		_line(panel, "Select a province to see construction details.")
		return preload("res://ui/tooltip_numbers.gd").panel(panel)

	if view.get("read_only",false):
		_line(panel,"%s - %d completed" % [building,int(view.get("built",0))])
		_line(panel,"View only. This province belongs to another nation.")
		return preload("res://ui/tooltip_numbers.gd").panel(panel)
	if building == "Artificial Island":
		panel.custom_minimum_size.x = minf(390,get_window().get_visible_rect().size.x-50)
		preload("res://ui/japan_trade_island.gd").quote(panel,view,false,true)
		return preload("res://ui/tooltip_numbers.gd").panel(panel)

	if float(view.get("development_speed",0))>0:
		_line(panel,"+%.0f%% local %s development speed when fully staffed. Effect scales with available Elite workers." % [100*float(view.development_speed),str(view.get("development_type",""))],POSITIVE)
	var limit := int(view.get("max_level",0))
	if building in ["River Dam","Irrigated Rice"] and (view.get("queued",0)>0 or (limit>0 and view.level>limit)):
		var busy := int(view.get("queued",0))>0
		_line(panel,building + ("  ·  Under construction" if busy else "  ·  Complete"))
		if busy: _line(panel,"%d construction days remaining" % view.days_left)
		_line(panel,"Irrigated paddies  %d / %d" % [view.rice_levels,view.irrigation_limit])
		if building=="River Dam":
			_line(panel,"The reservoir supplies fields in this province.")
		elif busy:
			if view.converts_farm: _line(panel,"Replaces one Farm at completion.",Color("#f8ce78"))
			_line(panel,"Net +%d food · Can feed %d more people" % [view.food,view.food_capacity],POSITIVE)
		else:
			_line(panel,"See Goods for the current harvest and food capacity.")
		_line(panel,str(view.reason),NEGATIVE)
		var blocker := str(view.get("removal_blocker",""))
		_line(panel, "Right-click to remove a completed level." if blocker.is_empty() else "Cannot remove · "+blocker,Color.WHITE if blocker.is_empty() else NEGATIVE)
		return preload("res://ui/tooltip_numbers.gd").panel(panel)
	var level_text := "%s · Level %d" % [building,view.level]
	if limit>0: level_text += " / %d" % limit
	if limit>0 and view.level>limit:
		level_text = "%s · Level %d / %d · Maximum" % [building,limit,limit]
	if view.has("landform"):
		var built := int(view.built)
		var queue := int(view.queued)
		var amount := str(built) + (" + 1 queued" if queue else "")
		_line(panel, "%s  ·  %s / %d" % [text, amount, limit])
		_line(panel, "%s  ·  %d free %s workers" % [view.landform, view.free_workers, view.workforce])
		if built > limit:
			_line(panel,"Existing levels stay active above the local limit.",Color("#f8ce78"))
		elif building == "Farm" and view.get("farm_expansion",0) > 0:
			_line(panel,"Agriculture adds 1 farm slot per level, up to %d more." % view.farm_expansion)
	else:
		_line(panel,level_text)
	if view.get("queued",0)>0:
		_line(panel,"Building now · %d days left. Price shown for the next level." % view.get("days_left",view.get("days",0)),Color("#ffd983"))
	if view.get("base_cost",0)>0 and view.level>1:
		_line(panel,"Base %.0f gold  ·  Level surcharge +%d%%" % [view.base_cost,5*int(view.level-1)])
	if building == "Academy":
		_line(panel, "%.2f gold · %d days" % [view.cost, view.days])
		_line(panel, "+10% national research speed while controlled", POSITIVE)
		_line(panel, "One per province · %d / 5 built or queued nationally" % int(view.get("national_reserved",0)))
	elif building == "River Dam":
		_line(panel, "%.2f gold · %d days" % [view.cost,view.days])
		if view.irrigation_limit > 0:
			_line(panel,"Reservoir capacity  ·  %d irrigated paddies" % view.irrigation_limit,POSITIVE)
			_line(panel,"Use Show site to see the dam and the next parcel.")
		else:
			_line(panel,"Needs an open river reach with room for a reservoir and fields.")
	elif building == "Irrigated Rice":
		_line(panel,"%.2f gold · %d days · %d rural workers" % [view.cost,view.days,view.workers])
		_line(panel,"4 food per paddy · A Farm produces 1 with 1,000 workers.")
		if view.get("converts_farm",false):
			_line(panel,"Replaces one Farm at completion. Frees 700 rural workers.",Color("#f8ce78"))
		_line(panel,"Net +%d food · Can feed %d more people" % [view.food,view.food_capacity],POSITIVE)
		_line(panel,"Extra food supports population growth over time.")
		if view.irrigation_limit > 0:
			_line(panel, "Irrigated paddies  %d / %d · %s" % [view.rice_levels,view.irrigation_limit, "Dam complete" if view.dam_built else "Dam required"])
	elif building == "Harbor":
		_line(panel, "%.2f gold · %d days · %d/10" % [view.cost,view.days,mini(10,int(view.level))])
		_line(panel, "Monthly catch  %.2f fish · %.2f pearls" % [view.goods.fish,view.goods.pearls])
		_line(panel, "At full authority in normal weather. Crew pay is included in upkeep.")
	elif view.workers > 0:
		_line(panel, "%.2f gold · %d days · %d %s workers" % [view.cost, view.days, view.workers, view.workforce])
	else:
		_line(panel, "%.2f gold · %d days" % [view.cost, view.days])
	if view.get("trade_bonus_pct",0)>0:
		var bonus := minf(view.trade_bonus_pct,maxf(0,view.trade_cap_pct-view.trade_total_pct))
		_line(panel,"National trade income  +%.0f pp  ·  %.0f%% / %.0f%% now" % [bonus,view.trade_total_pct,view.trade_cap_pct],POSITIVE if bonus>0 else NEGATIVE)
	if view.get("research_points",0)>0:
		_line(panel,"+%d research points per month · schools share a national cap of 30" % view.research_points,POSITIVE)
	for unit:Dictionary in units:
		if building not in unit.get("buildings",[]): continue
		var other:Array=unit.buildings.duplicate()
		other.erase(building)
		_line(panel,"Trains " + str(unit.name) + (" with " + " + ".join(other) if not other.is_empty() else ""),POSITIVE)
		if not unit.requirement.is_empty():
			_line(panel,"Needs " + str(unit.requirement))
	var net := float(view.net)
	var net_color := POSITIVE if net > 0 else NEGATIVE if net < 0 else Color.WHITE
	_line(panel, "Local net per month  %+.2f gold" % net, net_color)
	_line(panel, "Monthly value %+.2f · Upkeep %+.2f" % [view.gross, view.upkeep])
	if building=="Mine" and view.has("group"):
		if view.get("max_level",0)>0 and view.has("landform"):
			_line(panel,"Show mine locates the surveyed site. All levels share it.")
		if view.has("secondary_deposit"):
			_line(panel,"Exposed stone  ·  Local quarry",Color("#f8ce78"))
			_line(panel,"Province trade good stays " + str(view.trade_good).capitalize() + ".")
		elif view.trade_good in ["iron","copper","silver","gold","gems","salt","clay","stone"]:
			_line(panel,"Local deposit  " + str(view.trade_good).capitalize())
	elif GOODS.has(building):
		_line(panel, "Associated good  " + GOODS[building])
		if building == "Mine" and view.trade_good not in ["", "none"]:
			_line(panel, "Province trade good  " + str(view.trade_good).capitalize())
	if building == "Farm":
		_line(panel, "+1 daily army provisions")
	if building == "Training Ground":
		_line(panel, "+0.01 Army tradition monthly per completed level while controlled.")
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
	if building in ["Mine","Nitrary","Pasture"]:
		_line(panel,"+0.01 %s supply per staffed level; +10%% per level to the province's base %s supply." % [{"Mine":"Iron","Nitrary":"Saltpeter","Pasture":"Horses"}[building],{"Mine":"Iron","Nitrary":"Saltpeter","Pasture":"Horses"}[building]],POSITIVE)
	var allowed := bool(view.can_build)
	_line(panel, "Can build here" if allowed else "Cannot build here · " + str(view.reason), POSITIVE if allowed else NEGATIVE)
	var removal := str(view.get("removal_blocker", ""))
	if removal.is_empty():
		_line(panel, "Right-click to remove a completed level.")
	else:
		_line(panel, "Cannot remove · " + removal, NEGATIVE)
	return preload("res://ui/tooltip_numbers.gd").panel(panel)


func _line(panel: VBoxContainer, title: String, color := Color.WHITE) -> void:
	var label := Label.new()
	label.text = title
	label.custom_minimum_size.x = 295
	label.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	label.add_theme_color_override("font_color", color)
	panel.add_child(label)
