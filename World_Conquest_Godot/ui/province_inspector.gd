extends VBoxContainer
signal nation_focus(tag: String)
signal nation_diplomacy(tag: String)
## Read-only, compact province information. Main owns every action button below.
## The image stays bounded; only the text scrolls when the sidebar is short.

const Art = preload("res://ui/economy_style.gd")
const Controls = preload("res://ui/imperial_controls.gd")
const INK := Color("#292316")
const MUTED := Color("#685b41")
const PREVIEW_HEIGHT := 136
const ART_DIRECTORY := "res://Assets/ui/terrain/"
const MONTHS := ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]

static var _texture_cache: Dictionary = {}
static var _art_cache: Dictionary = {}
static var _asset_loads := 0

var host: Control
var _modifiers: PanelContainer
var _built := false
var _last_view: Dictionary = {}
var _last_message := ""
var _revision := 0
var _render_count := 0
var _image_path := ""
var _preview: PanelContainer
var _missing_image: Label
var _image: TextureRect
var _title: Label
var _title_row: HBoxContainer
var _local_goods: GridContainer
var _colonization_odds: Label
var _population_jump: Button
var _net_jump: Button
var _construction_jump: Button
var _show_levels: Button
var _levels_caption: Label
var _empty: Label
var _scroll: ScrollContainer
var _body: VBoxContainer
var _tabs: TabContainer
var _pages: Dictionary = {}
var _page_scrolls: Dictionary = {}
var _inhabited_rows: Array[Control] = []
var _fields: Dictionary = {}
var _buildings: VBoxContainer
var _building_grid: GridContainer
var _harbor_goods: Label
var _island_trade: Label
var _rice_yield: Label
var _building_rows: Dictionary = {}
var _jobs: VBoxContainer
var _job_rows: Dictionary = {}
var _cultures: VBoxContainer
var _culture_rows: Dictionary = {}
var _religions: VBoxContainer
var _religion_rows: Dictionary = {}
var _army_details: RichTextLabel
var _environment_icons: Dictionary = {}
var _capital_icon: TextureRect
var _tooltip_catalog: Dictionary = {}
var _title_rows: Dictionary = {}
var _title_cache: Dictionary = {}
var _project_status: Label
var _progress_rows: Dictionary={}
var _progress: VBoxContainer
var _fish: Button
var _colonize: Button
var _colony_status: Label
var _charts: Dictionary = {}
var _part_columns: Dictionary = {}
var _image_frame: StyleBoxFlat
var _image_dark := true
static var _art_catalog: Dictionary = {}
var _social_rows: Dictionary = {}
var _social: VBoxContainer
var _population_panel: PanelContainer
var _population_heading: Label
var _population_month: Label
var _population_breakdown: HBoxContainer
var _employment: Label
var _population_events: HBoxContainer

func show_army(army: Dictionary, own: bool) -> void:
	_ensure_ui()
	_army_details.visible = not army.is_empty()
	if army.is_empty(): return
	var lines := PackedStringArray([str(army.get("name", "Army")) + " — " + str(army.get("owner", "")),
		"Status: " + str(army.get("status", "Unknown"))])
	if own:
		lines.append("%d men · %s formation · leader %s" % [army.get("men", 0), army.get("formation", "line"), army.get("general_id", "None")])
		for regiment: Dictionary in army.get("regiments", []):
			lines.append("%s: %d men · morale %.0f%% · fortitude %.0f%%" % [regiment.get("unit", "Unit"), regiment.get("men", 0),
				100.0 * float(regiment.get("morale", 1)), 100.0 * float(regiment.get("fortitude", 1))])
	else:
		lines.append("Troops: Unknown\nComposition: Unknown\nLeader: Unknown")
	_army_details.text = "\n".join(lines)


func show_province(view: Dictionary) -> void:
	_ensure_ui()
	_update_capital_icon(view.get("province", {}))
	if view == _last_view and not _last_view.is_empty():
		return
	var province: Dictionary = view.get("province", {})
	if not view.get("ok", true) or province.is_empty():
		clear_details(str(view.get("message", "Select a location on the map.")))
		return
	if _employment!=null:
		var lines:=PackedStringArray(["Employment / total jobs"])
		for kind: String in ["Elite","Urban","Rural"]:
			var row:Dictionary=province.get("employment",{}).get(kind,{})
			lines.append("%s: %s / %s" % [kind,_number(row.get("employed",0)),_number(row.get("jobs",0))])
		_employment.text="\n".join(lines)
	var prior: Dictionary = _last_view.get("province", {})
	var prior_jobs: Dictionary = _last_view.get("jobs", {})
	var same_location := str(prior.get("id", prior.get("name", ""))) == str(province.get("id", province.get("name", "")))
	var position := _scroll.scroll_vertical if same_location else 0
	_last_view = view.duplicate(true)
	if _tabs.current_tab==0: _refresh_modifiers()
	var help: Label = _pages.Buildings.get_node_or_null("BuildHelp")
	if help!=null and host!=null:
		var owner := str(province.get("owner",""))
		var player := str(host.state.get("player_tag",""))
		if owner!=player:
			help.text = "View only · Build in a province you own."
		elif province.get("controller",owner)!=player:
			help.text = "Occupied · Regain control to build."
		else:
			help.text = "Click to build · Right-click to remove."
	_last_message = ""
	_revision += 1
	_render_count += 1
	_empty.hide()
	_title_row.show()
	_tabs.show()
	if not same_location:
		for page: ScrollContainer in _page_scrolls.values(): page.scroll_vertical = 0
	_title.text = str(province.get("name", province.get("id", "Location")))
	_update_preview(province)
	_update_environment_icons(province, prior)
	for key: String in ["region", "area", "market", "resource"]:
		_put(key, _text(province.get("area_name",province.get(key))) if key=="area" else _text(province.get(key)))
	_sync_titles(province)
	# Rebuilt title buttons also need the terrain restriction. Ordinary
	# passable-to-passable updates need no recursive button traversal.
	var impassable: bool = bool(province.get("impassable",false))
	var details_only: bool = impassable or bool(province.get("water",false)) or province.get("owner","")=="Neutral"
	var prior_details_only: bool = bool(prior.get("impassable",false)) or bool(prior.get("water",false)) or prior.get("owner","")=="Neutral"
	if impassable or prior.is_empty() or prior.get("impassable",false) or details_only!=prior_details_only:
		_set_impassable(impassable,details_only)
	var projects := PackedStringArray()
	for project: Dictionary in view.get("projects", []):
		projects.append("%s: %d / %d days%s" % [str(project.get("kind", "Project")).capitalize(), project.get("progress", 0),
			project.get("required_days", 0), " (paused during occupation)" if project.get("kind") == "core" and province.get("controller") != province.get("owner") else ""])
	_project_status.text = "\n".join(projects)
	_project_status.visible = not projects.is_empty()
	var current:={}
	for project: Dictionary in view.get("projects",[]):
		var key: String=project.kind
		current[key]=true
		if not _progress_rows.has(key):
			var bar:=ProgressBar.new();bar.custom_minimum_size.y=16;_progress.add_child(bar);_progress_rows[key]=bar
		var bar: ProgressBar=_progress_rows[key];bar.show();bar.max_value=maxi(1,int(project.required_days));bar.value=project.progress
		bar.tooltip_text="%s: %d / %d days" % [key.capitalize(),project.progress,project.required_days]
	for key: String in _progress_rows:
		if not current.has(key):_progress_rows[key].hide()
	var fishing: Dictionary=view.get("fishing",{})
	_fish.visible=province.get("water",false) and (fishing.get("reason","").is_empty() or not fishing.get("active",{}).is_empty())
	_fish.disabled=not fishing.get("reason","").is_empty()
	var odds:Dictionary=view.get("colonization_goods",{})
	_colonization_odds.visible=not odds.is_empty()
	var chance_lines:=PackedStringArray(["Trade good on colonization:"])
	for good:String in odds:chance_lines.append("%s: %.3f%%" % [good.replace("_"," ").capitalize(),float(odds[good])])
	_colonization_odds.text="\n".join(chance_lines)
	_colonization_odds.tooltip_text="88.75% weighted from the eight nearest settled provinces. Coal has 10%. Gold and Silver share a fixed 1.25% chance. Rolled once when colonization completes."
	var produced:Array=view.get("local_production",[])
	var signature:=JSON.stringify(produced)
	if _local_goods.get_meta("signature","")!=signature:
		_local_goods.set_meta("signature",signature)
		for child in _local_goods.get_children():_local_goods.remove_child(child);child.queue_free()
		for item:Dictionary in produced:
			var cell:=VBoxContainer.new();cell.size_flags_horizontal=SIZE_EXPAND_FILL;_local_goods.add_child(cell)
			var value:=Label.new();value.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;value.size_flags_horizontal=SIZE_EXPAND_FILL;value.text="%s: %.2f" % [str(item.good).replace("_"," ").capitalize(),float(item.amount)];cell.add_child(value)
			var units:=Label.new();units.text=str(item.unit) if str(item.unit)!="gold/month" else "";units.visible=not units.text.is_empty();units.add_theme_font_size_override("font_size",12);cell.add_child(units)
			cell.tooltip_text="Civilian goods use the existing value economy (gross gold/month). Iron, Saltpeter and Horses supply amounts are actual stockpile inputs. Output reflects staffing, weather, control and Authority."
	_fish.text="Fishing expedition (%d days left)" % maxi(0,int(fishing.active.get("end_day",0))-int(host.state.get("day",0))) if not fishing.get("active",{}).is_empty() else "Fishing expedition"
	_fish.tooltip_text="5 gold, 90 days. Return with 20-40 gold, 5 prestige or 3 stability.\n"+str(fishing.get("reason",""))
	var colony: Dictionary=province.get("colonization",{})
	var terms: Dictionary=view.get("colonize",{})
	var active: bool=terms.get("active",false)
	var reason:=str(terms.get("reason",""))
	_colonize.visible=province.get("owner","")=="Neutral" and not province.get("water",false) and not province.get("impassable",false) and province.get("habitable",true)
	_colonize.disabled=not terms.get("available",false)
	_colonize.text="Settlement paused" if active and not reason.is_empty() else "Settlers en route" if active else "Send settlers"
	if terms.has("cost"):_colonize.text+="  ·  %.2f gold" % terms.cost
	_colony_status.visible=_colonize.visible
	var lines:=PackedStringArray()
	if terms.has("required"):
		var title:="Settlers  %d / %d" % [terms.sent,terms.required]
		if terms.has("days") and (not active or reason.is_empty()):title+="  ·  ~%d days" % terms.days
		lines.append(title)
	if terms.has("source_name"):
		lines.append("%s via %s" % ["Sea" if terms.sea else "Land",terms.source_name])
	if terms.has("donor_name") and terms.source!=terms.donor:lines.append("Settlers from %s" % terms.donor_name)
	if terms.has("paid"):lines.append("Paid %.2f gold" % terms.paid)
	for tag: String in colony.get("settlers",{}):
		if tag!=host.state.player_tag:
			lines.append("%s  ·  %d settlers" % [host.state.countries.get(tag,{}).get("short_name",tag),colony.settlers[tag]])
	if not reason.is_empty():lines.append(reason)
	_colony_status.text="\n".join(lines)
	_colonize.tooltip_text="One Adventurer leads rural settlers. The first realm to reach the target gains control and a core. Local culture and faith remain.\nCosts are paid once at dispatch. Terrain and sea travel increase costs and travel time. Commissioned expeditions and national values can shorten the estimate.\nRecall through Adventurers. Arrivals stay and costs are not refunded."
	if not reason.is_empty():_colonize.tooltip_text+="\n"+reason
	var inhabited: bool = not bool(province.get("water", false)) and bool(province.get("habitable", true))
	_sync_shortcuts(view, inhabited and not details_only)
	for row: Control in _inhabited_rows: row.visible = inhabited
	# Daily authority, weather and construction timers can change while
	# census data, demographics and completed buildings stay identical.
	var reuse_sections := same_location and not prior.is_empty() and not bool(prior.get("water",false)) and bool(prior.get("habitable",true))
	if not reuse_sections or not inhabited or prior.get("jp_population") != province.get("jp_population") or prior.get("jp_vacancies") != province.get("jp_vacancies"):
		_sync_population(province if inhabited else {})
	_rice_yield.visible = inhabited and view.has("irrigation")
	if _rice_yield.visible:
		var works: Dictionary = view.irrigation
		_rice_yield.text = "Irrigated rice  ·  %d / %d paddies\n%.2f food  ·  Supports %d residents" % [works.plots,works.limit,works.food,works.capacity]
		_rice_yield.tooltip_text = "The reservoir supplies fields in this province. Each fully staffed paddy adds 4 food with 300 rural workers.\nFood increases population capacity and supplies armies. Vacancies reduce the harvest. Occupation interrupts it."
	_island_trade.visible = inhabited and view.has("dutch_trade")
	if _island_trade.visible:
		var charter: Dictionary = province.get("dutch_settlement",{})
		var settled := bool(charter.get("founded",false))
		var caption := "Dutch port" if settled else "Trade Island %d/%d mo" % [charter.get("months",0),view.island_wait]
		_island_trade.text = "%s  ·  %+.2f" % [caption,view.dutch_trade-view.island_upkeep]
		_island_trade.tooltip_text = "Dutch trade %+.2f  ·  Upkeep −%.2f\n%s  ·  %d residents, including %d merchants\nTrade enters national income while controlled. Upkeep is included above. Figures precede national modifiers." % [view.dutch_trade,view.island_upkeep,"Founders" if settled else "Pledged",view.dutch_residents,view.dutch_merchants]
	_harbor_goods.visible = inhabited and view.has("harbor_goods")
	if _harbor_goods.visible:
		_harbor_goods.text = "Harbor  ·  Level %d/10\nFish %.3f  ·  Pearls %.3f  ·  Net %+.2f" % [province.buildings.Harbor,view.harbor_goods.fish,view.harbor_goods.pearls,view.harbor_net]
		_harbor_goods.tooltip_text = "Income is included in local production. Each level adds 0.30 export capacity and 0.12 percentage points to the craft trade bonus before its cap."
	if inhabited:
		var urban: Variant = province.get("urban")
		var rural: Variant = province.get("rural")
		_put("population", _number(float(urban) + float(rural)) if _numeric(urban) and _numeric(rural) else "—")
		var development: Dictionary = province.get("development", {})
		for key: String in ["Agriculture", "Commerce", "Infrastructure"]:
			_put(key, _number(development.get(key)))
		_put("focus", _text(province.get("development_focus")))
		for key: String in ["Agriculture","Commerce","Infrastructure","focus"]:
			if _fields.has(key):_fields[key].get_parent().hide()
		_put("unrest", _number(maxf(0,float(province.get("unrest",0))), 1))
		_put("authority", _number(province.get("authority", 0), 1) + "%")
		_fields.authority.mouse_filter = Control.MOUSE_FILTER_STOP
		_fields.authority.tooltip_text = "Authority recovers on the monthly tick only after coring: 0.3125 points per eligible elapsed day (25%% faster). Distance from the nearest owned, controlled capital/courthouse sets the maximum with an exponential penalty. Lower Authority reduces Crown income.\nCalculated limit: %.1f%%" % float(province.get("authority_target",0))
		var authority_names := {"base":"Fixed base", "distance":"Distance from authority source", "corruption":"Corruption", "occupation":"Occupation", "religious_unity":"Religious unity", "local":"Local modifier", "temporary":"Temporary modifiers"}
		for key: String in province.get("authority_breakdown", {}): _fields.authority.tooltip_text += "\n%s: %+.2f points" % [authority_names.get(key,key),province.authority_breakdown[key]]
		var economy: Dictionary = view.get("economy", {})
		for key: String in ["gross", "upkeep", "net"]:
			_put(key, _number(economy.get(key), 2))
		if not reuse_sections or prior.get("buildings") != province.get("buildings"):
			_sync_buildings(province.get("buildings", {}))
		if not reuse_sections or prior_jobs != view.get("jobs", {}) or prior.get("owner") != province.get("owner"):
			_sync_jobs(view.get("jobs", {}) if host==null or province.get("owner","")==host.state.get("player_tag","") else {})
		var demographics: Dictionary = province.get("demographics", {})
		if not reuse_sections or prior.get("demographics", {}) != demographics:
			_cultures.show()
			_sync_parts(_cultures, _culture_rows, demographics.get("cultures", {}))
			_sync_parts(_religions, _religion_rows, demographics.get("religions", {}))
			_sync_parts(_social, _social_rows, demographics.get("social_groups", {}), demographics.get("social_counts", {}))
			for kind: String in _charts:
				_charts[kind].configure(demographics.get(kind, {}))
			_social.tooltip_text = "Exclusive social status shares of total population. Elite: Nobility, Burghers, Clergy and Crown household members.\nThe counts beside these shares use this same exclusive census; Elite and Nomads are not counted again as Urban or Rural.\nPopulation by status: " + str(demographics.get("social_counts", {}))
	else:
		_buildings.hide()
		_jobs.hide()
		_cultures.hide()
		_religions.hide()
		_social.hide()
	if is_inside_tree():
		_restore_scroll.call_deferred(position, _revision)
	else:
		_scroll.scroll_vertical = position


func clear_details(message: String = "Select a location on the map.") -> void:
	_ensure_ui()
	_army_details.hide()
	if _last_view.is_empty() and _last_message == message:
		return
	_last_view.clear()
	_last_message = message
	_revision += 1
	_preview.hide()
	_title_row.hide()
	_tabs.hide()
	_empty.text = message
	_empty.show()


func _ensure_ui() -> void:
	if _built:
		return
	_built = true
	add_theme_constant_override("separation", 4)
	size_flags_horizontal = Control.SIZE_EXPAND_FILL
	size_flags_vertical = Control.SIZE_EXPAND_FILL
	_preview = PanelContainer.new()
	_preview.name = "TerrainPreview"
	_preview.clip_contents = true
	var frame := StyleBoxFlat.new()
	_image_frame = frame
	frame.bg_color = Color("#b9a98a") if _image_dark else Color("#cec5b6")
	frame.border_color = Color("#d9ad62") if _image_dark else Color("#78634c")
	frame.set_border_width_all(2)
	frame.set_corner_radius_all(3)
	frame.content_margin_left = 3
	frame.content_margin_right = 3
	frame.content_margin_top = 3
	frame.content_margin_bottom = 3
	_preview.add_theme_stylebox_override("panel", frame)
	add_child(_preview)
	_image = TextureRect.new()
	_image.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_image.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
	_image.custom_minimum_size.y = PREVIEW_HEIGHT
	_image.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_preview.add_child(_image)
	var icons := HBoxContainer.new()
	icons.name = "EnvironmentIcons"
	icons.position = Vector2(6, 6)
	_image.add_child(icons)
	_tooltip_catalog = JSON.parse_string(FileAccess.get_file_as_string("res://data/content/location_icon_tooltips.json"))
	for kind: String in ["terrain", "vegetation", "weather", "climate"]:
		var icon := TextureRect.new()
		icon.texture = _asset("res://Assets/ui/location_icons/" + kind + ".png")
		icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		icon.custom_minimum_size = Vector2(30, 30)
		icons.add_child(icon)
		_environment_icons[kind] = icon
	_capital_icon = TextureRect.new()
	_capital_icon.name = "CapitalProvinceIcon"
	_capital_icon.texture = _asset("res://Assets/ui/location_icons/capital.png")
	_capital_icon.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	_capital_icon.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	_capital_icon.custom_minimum_size = Vector2(30, 30)
	icons.add_child(_capital_icon)
	_capital_icon.hide()
	_title = _label("", 22, true)
	_title.name = "ProvinceName"
	_title_row = HBoxContainer.new()
	add_child(_title_row)
	_title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_title.text_overrun_behavior = TextServer.OVERRUN_TRIM_ELLIPSIS
	_title.mouse_filter = MOUSE_FILTER_PASS
	_title_row.add_child(_title)
	_population_jump = _shortcut("Society", "population")
	_net_jump = _shortcut("Goods", "income")
	_construction_jump = _shortcut("Buildings", "development")
	_empty = _label("Select a location on the map.", 17)
	_empty.name = "EmptySelection"
	_empty.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	add_child(_empty)
	_tabs = TabContainer.new()
	_tabs.name = "LocationTabs"
	_tabs.add_theme_font_size_override("font_size", 14)
	_tabs.get_tab_bar().add_theme_font_size_override("font_size", 14)
	_tabs.get_tab_bar().scrolling_enabled = false
	_tabs.use_hidden_tabs_for_min_size = true
	_tabs.size_flags_vertical = Control.SIZE_EXPAND_FILL
	add_child(_tabs)
	for section: String in ["Details", "Buildings", "Society", "Goods", "Recruitment"]:
		var scroll := ScrollContainer.new()
		scroll.name = section
		scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_SHOW_NEVER
		scroll.custom_minimum_size.y = 72
		_tabs.add_child(scroll)
		var content := VBoxContainer.new()
		content.name = section + "Facts"
		content.add_theme_constant_override("separation", 3)
		content.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		scroll.add_child(content)
		_pages[section] = content
		_page_scrolls[section] = scroll
	compact_tabs()
	resized.connect(_fit_preview)
	_tabs.tab_changed.connect(func(tab: int):
		_fit_preview()
		if tab == 0 and host != null: host._after_day(self,_refresh_modifiers))
	_scroll = _page_scrolls.Details
	_body = _pages.Details
	_army_details = RichTextLabel.new()
	_army_details.name = "ArmyDetails"
	_army_details.fit_content = true
	_army_details.scroll_active = false
	_army_details.add_theme_color_override("default_color", INK)
	_army_details.hide()
	_body.add_child(_army_details)

	_pair(_body, "Region", "region", "Area", "area")
	for role: String in ["Ownership", "Cores", "Claims"]:
		var row := HFlowContainer.new()
		_body.add_child(row)
		_title_rows[role] = row
	_project_status = _label("")
	_project_status.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_body.add_child(_project_status)
	_progress=VBoxContainer.new();_body.add_child(_progress)
	_fish=Button.new();_fish.text="Fishing expedition";_body.add_child(_fish)
	_fish.pressed.connect(func():host._act("fishing_expedition",{"province":str(_last_view.province.id)}))
	_colonize=Button.new();_colonize.text="Send settlers";_body.add_child(_colonize)
	_colonize.pressed.connect(func():host._act("agent_task",{"type":"colonize","target":str(_last_view.province.id)}))
	_colony_status=_label("");_colony_status.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;_body.add_child(_colony_status)
	_pair(_pages.Goods, "Market", "market", "Trade good", "resource")
	var population := HBoxContainer.new()
	population.add_theme_constant_override("separation", 12)
	_pages.Society.add_child(population)
	# The exclusive census next to the pie chart already shows these counts.
	_cell(population, "Population", "population", true)
	population.hide()
	var goods_heading:=Label.new();goods_heading.text="Local production";_pages.Goods.add_child(goods_heading)
	_local_goods=GridContainer.new();_local_goods.name="LocalProduction";_local_goods.columns=2;_local_goods.size_flags_horizontal=SIZE_EXPAND_FILL;_local_goods.add_theme_constant_override("h_separation",14);_pages.Goods.add_child(_local_goods)
	_colonization_odds=Label.new();_colonization_odds.name="ColonizationGoodsChances";_colonization_odds.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;_pages.Details.add_child(_colonization_odds)
	_build_population_panel()
	_employment=Label.new();_employment.name="Employment";_employment.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	_pages.Society.add_child(_employment)
	_pair(_pages.Goods, "Agriculture", "Agriculture", "Commerce", "Commerce", true)
	_inhabited_rows.append(_pages.Goods.get_child(-1))
	_pair(_pages.Buildings, "Infrastructure", "Infrastructure", "Focus", "focus")
	_inhabited_rows.append(_pages.Buildings.get_child(-1))
	var unrest := HBoxContainer.new()
	_pages.Details.add_child(unrest)
	_cell(unrest, "Unrest", "unrest", true)
	_cell(unrest, "Authority", "authority", true)
	_inhabited_rows.append(unrest)
	_pair(_pages.Goods, "Production", "gross", "Upkeep", "upkeep", true)
	_inhabited_rows.append(_pages.Goods.get_child(-1))
	var net := HBoxContainer.new()
	_pages.Goods.add_child(net)
	_harbor_goods = Label.new()
	_harbor_goods.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_harbor_goods.mouse_filter = Control.MOUSE_FILTER_STOP
	_harbor_goods.hide()
	_pages.Goods.add_child(_harbor_goods)
	_rice_yield = Label.new()
	_rice_yield.mouse_filter = Control.MOUSE_FILTER_STOP
	_rice_yield.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_rice_yield.hide()
	_pages.Goods.add_child(_rice_yield)
	_island_trade = Label.new()
	_island_trade.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_island_trade.mouse_filter = Control.MOUSE_FILTER_STOP
	_island_trade.hide()
	_pages.Goods.add_child(_island_trade)
	_cell(net, "Net", "net", true)
	_inhabited_rows.append(net)
	_buildings = _group("Built levels", "development", "Buildings")
	_building_grid = GridContainer.new()
	_building_grid.columns = 2
	_building_grid.add_theme_constant_override("h_separation", 12)
	_building_grid.add_theme_constant_override("v_separation", 1)
	_buildings.add_child(_building_grid)
	_show_levels = Button.new()
	_show_levels.name = "ToggleBuiltLevels"
	_show_levels.custom_minimum_size = Vector2(70,23)
	_show_levels.add_theme_font_size_override("font_size",13)
	_show_levels.toggle_mode = true
	_show_levels.text = "Show  ▾"
	_show_levels.tooltip_text = "Show the complete list of built levels. The numbers on the tiles also show completed levels."
	_show_levels.toggled.connect(func(open: bool):
		_building_grid.visible = open
		_show_levels.text = "Hide  ▴" if open else "Show  ▾")
	var heading: HBoxContainer = _buildings.get_child(0)
	_levels_caption = heading.get_child(-1)
	_levels_caption.size_flags_horizontal = SIZE_EXPAND_FILL
	heading.add_child(_show_levels)
	_building_grid.hide()
	_jobs = _group("Construction", "development", "Buildings")
	_cultures = _group("Cultures", "culture", "Society")
	_religions = _group("Religions", "", "Society")
	_social = _group("Social status", "", "Society")
	for entry: Array in [["cultures", _cultures], ["religions", _religions], ["social_groups", _social]]:
		var chart := preload("res://ui/share_chart.gd").new()
		chart.name = str(entry[0]) + "Chart"
		chart.custom_minimum_size = Vector2(111, 111)
		chart.size_flags_horizontal = Control.SIZE_SHRINK_CENTER
		var row := HBoxContainer.new()
		row.name = str(entry[0]) + "Distribution"
		entry[1].add_child(row)
		var text_column := VBoxContainer.new()
		text_column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		text_column.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		row.add_child(text_column)
		row.add_child(chart)
		chart.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
		_part_columns[entry[0]] = text_column
		entry[1].set_meta("text_column", text_column)
		_charts[entry[0]] = chart
	_preview.hide()
	_title_row.hide()
	_tabs.hide()


func page_body(section: String) -> VBoxContainer:
	_ensure_ui()
	return _pages[section]


func buildings_selected() -> bool:
	return _tabs.get_tab_control(_tabs.current_tab) == _page_scrolls["Buildings"]


func building_preview(building: String) -> Dictionary:
	var preview: Dictionary = _last_view.get("building_previews", {}).get(building, {})
	if not preview.is_empty() and host!=null and _last_view.get("province",{}).get("owner","")!=host.state.get("player_tag",""):
		return preview
	# Only some special structures carry their own timer. Standard quotes
	# describe the next level, whose duration can differ from work underway.
	var job: Dictionary = _last_view.get("jobs",{}).get(building,{})
	if preview.get("queued",0)>0 and job.has("days"):
		preview = preview.duplicate()
		preview.days_left = maxi(0,int(job.days)-int(job.get("progress",0)))
	return preview


func _refresh_modifiers() -> void:
	if host==null or _tabs.current_tab!=0 or _last_view.is_empty(): return
	if _modifiers==null:
		_modifiers=preload("res://ui/modifier_strip.gd").new()
		_pages.Details.add_child(_modifiers)
	_modifiers.configure(host,"province",str(_last_view.province.get("id","")))

func _fit_preview() -> void:
	# Tab contents scroll below a stable portrait; never resize it per tab.
	if _image != null: _image.custom_minimum_size.y = PREVIEW_HEIGHT

func _shortcut(section: String, symbol: String) -> Button:
	var jump := Button.new()
	jump.name = "GoTo" + section
	if symbol == "population":
		jump.icon = Controls._icon("people18",18,18,'<g fill="url(#brass)"><circle cx="9" cy="5" r="3"/><circle cx="3" cy="7" r="2"/><circle cx="15" cy="7" r="2"/><path d="M5 16v-3q0-4 4-4t4 4v3H5M0 15v-3q0-2 2-2h2v5H0M14 15v-5h2q2 0 2 2v3Z"/></g>')
	else:
		jump.icon = Art._icon_texture(symbol,18)
	jump.add_theme_font_size_override("font_size",14)
	jump.add_theme_constant_override("h_separation",3)
	jump.pressed.connect(func():
		var tab: ScrollContainer = _page_scrolls[section]
		if not _tabs.is_tab_hidden(tab.get_index()):
			_tabs.current_tab = tab.get_index()
			tab.scroll_vertical = 0)
	_title_row.add_child(jump)
	return jump

func _sync_shortcuts(view: Dictionary, enabled: bool) -> void:
	_title.tooltip_text = _title.text
	if _fields.has("net") and view.get("economy",{}).has("net"):
		var value_ink := Color("#335823") if view.economy.net >= 0 else Color("#8d291b")
		if _fields.net.get_theme_color("font_color") != value_ink: _fields.net.add_theme_color_override("font_color",value_ink)
	var p: Dictionary = view.province
	var money: Dictionary = view.get("economy",{})
	var jobs: Dictionary = view.get("jobs",{})
	_population_jump.visible = enabled and _numeric(p.get("urban")) and _numeric(p.get("rural"))
	_net_jump.visible = enabled and _numeric(money.get("net"))
	_construction_jump.visible = enabled and not jobs.is_empty()
	if _population_jump.visible:
		var count := int(p.urban) + int(p.rural)
		_population_jump.text = _number(count)
		var groups: Dictionary=p.get("demographics",{}).get("social_counts",{})
		var lines:=PackedStringArray([_number(count)+" inhabitants"])
		for kind: String in ["Elite","Urban","Rural","Nomads"]:
			if kind=="Nomads" and int(groups.get(kind,0))==0:continue
			lines.append(kind+": "+_number(groups.get(kind,0)))
		_population_jump.tooltip_text="\n".join(lines)
	if _net_jump.visible:
		_net_jump.text = "%+.2f" % float(money.net)
		_tint_income(float(money.net))
		_net_jump.tooltip_text = "Monthly production %.2f gold · Upkeep %.2f\nLocal net %+.2f gold before national modifiers. Open Goods." % [money.get("gross",0),money.get("upkeep",0),money.net]
	if _construction_jump.visible:
		_construction_jump.text = str(jobs.size())
		var lines := PackedStringArray(["Open construction"])
		for kind: String in jobs:
			var job: Dictionary = jobs[kind]
			lines.append("%s · %d days left" % [kind,maxi(0, int(job.get("days",job.get("required_days",0)))-int(job.get("progress",0)))])
		_construction_jump.tooltip_text = "\n".join(lines)

func compact_tabs() -> void:
	if not is_instance_valid(_tabs): return
	for role: String in ["tab_selected", "tab_unselected", "tab_hovered", "tab_disabled"]:
		var box := get_theme_stylebox(role, "TabContainer").duplicate() as StyleBox
		box.content_margin_left = 6
		box.content_margin_right = 6
		_tabs.add_theme_stylebox_override(role, box)


func _label(text: String, px: int = 16, bold: bool = false) -> Label:
	var label: Label = Art.label(text, px, INK, bold)
	label.add_theme_color_override("font_shadow_color", Color.TRANSPARENT)
	label.add_theme_constant_override("shadow_offset_x", 0)
	label.add_theme_constant_override("shadow_offset_y", 0)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	return label


func _pair(parent: VBoxContainer, title_a: String, key_a: String, title_b: String, key_b: String, numeric: bool = false) -> void:
	var row := HBoxContainer.new()
	row.add_theme_constant_override("separation", 12)
	parent.add_child(row)
	_cell(row, title_a, key_a, numeric)
	_cell(row, title_b, key_b, numeric)


func _cell(parent: HBoxContainer, title: String, key: String, numeric: bool) -> void:
	var cell := HBoxContainer.new()
	cell.add_theme_constant_override("separation", 6)
	cell.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	cell.size_flags_vertical = Control.SIZE_SHRINK_CENTER
	parent.add_child(cell)
	cell.add_child(_label(title, 16, true))
	var value := _label("—", 16)
	value.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	value.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT if numeric else HORIZONTAL_ALIGNMENT_LEFT
	cell.add_child(value)
	_fields[key] = value


func _group(title: String, symbol: String = "", section: String = "Details", auto_visibility: bool = true) -> VBoxContainer:
	var group := VBoxContainer.new()
	group.add_theme_constant_override("separation", 1)
	if section == "Society":
		var frame := PanelContainer.new()
		frame.name = title.replace(" ", "") + "Border"
		var style := StyleBoxFlat.new(); style.bg_color = Color(0.85,0.80,0.71,0.18)
		style.border_color = Color("#8b744b"); style.set_border_width_all(1); style.set_content_margin_all(7)
		frame.add_theme_stylebox_override("panel", style)
		_pages[section].add_child(frame); frame.add_child(group)
		if auto_visibility:
			group.visibility_changed.connect(func(): frame.visible = group.visible)
	else: _pages[section].add_child(group)
	var heading := HBoxContainer.new()
	heading.add_theme_constant_override("separation", 6)
	group.add_child(heading)
	if not symbol.is_empty():
		var emblem: Control = Art.icon(symbol, 17)
		emblem.modulate = Color("#50401e")
		heading.add_child(emblem)
	var name := _label(title, 16, true)
	heading.add_child(name)
	return group


func _build_population_panel() -> void:
	var group := _group("Growth & migration", "", "Society", false)
	_population_panel = group.get_parent() as PanelContainer
	_population_panel.name = "MonthlyPopulation"
	_population_panel.mouse_filter = Control.MOUSE_FILTER_PASS
	_population_panel.hide()
	var heading := group.get_child(0) as HBoxContainer
	_population_heading = heading.get_child(0) as Label
	_population_month = _label("", 14)
	_population_month.add_theme_color_override("font_color", MUTED)
	_population_month.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_population_month.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	heading.add_child(_population_month)
	_fields.growth = _label("", 17, true)
	heading.add_child(_fields.growth)
	_pair(group, "Natural", "natural", "Net migration", "migration", true)
	_population_breakdown = group.get_child(-1) as HBoxContainer
	_population_events = HBoxContainer.new()
	group.add_child(_population_events)
	_cell(_population_events, "Events this month", "event_delta", true)
	# Any point in the panel opens the same details. The scroll wheel still
	# passes to the Society tab, even on a short sidebar.
	for control: Node in _population_panel.find_children("*", "Control", true, false):
		(control as Control).mouse_filter = Control.MOUSE_FILTER_IGNORE


static func _signed_count(amount: int) -> String:
	return ("+" if amount > 0 else "−" if amount < 0 else "") + _number(absi(amount))


func _sync_population(province: Dictionary) -> void:
	# Japanese land may receive an event before the first monthly census.
	var report: Dictionary = province.get("jp_population", {})
	var month := int(report.get("month", 0)) - 1
	var events := int(report.get("event_delta", 0))
	var census := report.has("natural")
	_population_panel.visible = month >= 0 and (census or events != 0)
	if not _population_panel.visible:
		_population_panel.tooltip_text = ""
		return
	_population_month.text = "%s %d" % [MONTHS[month % 12], 1400 + floori(month / 12.0)]
	_population_heading.text = "Growth & migration" if census else "Population events"
	_population_breakdown.visible = census
	_population_events.visible = census and events != 0
	var natural := int(report.get("natural", 0))
	var arrivals := int(report.get("incoming", 0))
	var departures := int(report.get("outgoing", 0))
	var migration := arrivals - departures
	var changes := {"growth": natural + migration if census else events, "natural": natural, "migration": migration, "event_delta": events}
	for key: String in changes:
		var delta: int = changes[key]
		_put(key, _signed_count(delta))
		_fields[key].add_theme_color_override("font_color", Color("#25613a") if delta > 0 else Color("#923528") if delta < 0 else MUTED)
	if not census:
		_population_panel.tooltip_text = "Population change from events in %s    %s\nGrowth and migration have yet to be recorded." % [_population_month.text, _signed_count(events)]
		return
	var lines := PackedStringArray([
		"Growth and migration in %s    %s" % [_population_month.text, _signed_count(natural + migration)],
		"Births minus deaths    %s  (%+.2f%% per year)" % [_signed_count(natural), float(report.get("annual_rate", 0))],
		"Net migration    %s  (%s in, %s out)" % [_signed_count(migration), _number(arrivals), _number(departures)]
	])
	if int(report.get("dutch_arrivals",0)) > 0:
		lines.append("Of those arrivals, %s came from the Netherlands." % _number(report.dutch_arrivals))
	var destination := str(report.get("destination", ""))
	if departures > 0 and not destination.is_empty():
		lines.append("Destination    " + destination)
	if events != 0:
		lines.append("Events this month    %s  (counted separately)" % _signed_count(events))
	lines.append("")
	var urbanized := int(report.get("urbanized", 0))
	if urbanized != 0:
		lines.append("Within the province    %s moved %s" % [_number(absi(urbanized)), "to town" if urbanized > 0 else "to the countryside"])
	lines.append("Sustainable population    " + _number(report.get("capacity")))
	var vacancies: Dictionary = province.get("jp_vacancies", {})
	if not vacancies.is_empty():
		lines.append("Open jobs    %s urban, %s rural" % [_number(vacancies.get("urban", 0)), _number(vacancies.get("rural", 0))])
		lines.append("Includes jobs from construction already ordered.")
	var pressures := str(report.get("pressures", "")).strip_edges()
	if not pressures.is_empty():
		lines.append("")
		lines.append("Local factors")
		var line := ""
		for factor: String in pressures.split(", ", false):
			if not line.is_empty() and line.length() + factor.length() > 44:
				lines.append(line)
				line = ""
			line += ("  ·  " if not line.is_empty() else "") + factor
		lines.append(line)
	_population_panel.tooltip_text = "\n".join(lines)


func _put(key: String, value: String) -> void:
	var label: Label = _fields[key]
	if label.text != value:
		label.text = value
	label.tooltip_text = value


func _sync_buildings(levels: Dictionary) -> void:
	var visible_count := 0
	var names := levels.keys()
	names.sort()
	for raw: Variant in names:
		var name := str(raw)
		if not _numeric(levels[name]) or float(levels[name]) <= 0.0:
			continue
		if not _building_rows.has(name):
			var row := HBoxContainer.new()
			row.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			row.add_theme_constant_override("separation", 6)
			_building_grid.add_child(row)
			var caption := _label(name)
			caption.size_flags_horizontal = Control.SIZE_EXPAND_FILL
			caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
			caption.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
			row.add_child(caption)
			var value := _label("")
			value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
			row.add_child(value)
			_building_rows[name] = {"node": row, "value": value}
		var entry: Dictionary = _building_rows[name]
		(entry.node as Control).show()
		(entry.value as Label).text = _number(levels[name])
		_building_grid.move_child(entry.node, visible_count)
		visible_count += 1
	for name: String in _building_rows:
		if not levels.has(name) or not _numeric(levels[name]) or float(levels[name]) <= 0.0:
			(_building_rows[name].node as Control).hide()
	_buildings.visible = visible_count > 0
	_levels_caption.text = "Built levels  ·  %d type%s" % [visible_count, "" if visible_count==1 else "s"]


func _sync_jobs(jobs: Dictionary) -> void:
	var names := jobs.keys()
	names.sort()
	for index in names.size():
		var kind := str(names[index])
		if not jobs[kind] is Dictionary:
			continue
		var job: Dictionary = jobs[kind]
		if not _job_rows.has(kind):
			_job_rows[kind] = _named_row(_jobs, kind)
			var line: HBoxContainer = _job_rows[kind].node
			var bar := ProgressBar.new()
			bar.name = "BuildProgress"
			bar.size_flags_vertical = Control.SIZE_SHRINK_CENTER
			bar.custom_minimum_size = Vector2(92,10)
			bar.show_percentage = false
			bar.add_theme_stylebox_override("background", Controls.plate("d1c3a3","948057",0,3))
			bar.add_theme_stylebox_override("fill", Controls.plate("647c43","56602a",0,3))
			line.add_child(bar)
			line.move_child(bar, 1)
			_job_rows[kind].bar = bar
		var entry: Dictionary = _job_rows[kind]
		(entry.node as Control).show()
		var done := int(job.get("progress",0))
		var goal := maxi(1, int(job.get("days", job.get("required_days",1))))
		var remaining := maxi(0,goal-done)
		(entry.value as Label).text = preload("res://ui/campaign_date.gd").after(remaining,host.state)
		(entry.bar as ProgressBar).max_value = goal
		(entry.bar as ProgressBar).value = done
		(entry.bar as ProgressBar).tooltip_text = "%s · %d / %d construction days" % [kind,done,goal]
		_jobs.move_child(entry.node, index + 1)
	for kind: String in _job_rows:
		if not jobs.has(kind):
			(_job_rows[kind].node as Control).hide()
	_jobs.visible = not jobs.is_empty()


func _sync_parts(group: VBoxContainer, cache: Dictionary, parts: Dictionary, counts: Dictionary = {}) -> void:
	var names := parts.keys()
	names.sort()
	var text_column: VBoxContainer = group.get_meta("text_column", group)
	for index in names.size():
		var name := str(names[index])
		if not cache.has(name):
			cache[name] = _named_row(text_column, name)
		var entry: Dictionary = cache[name]
		if name=="Nomads" and float(parts.get(name,0))<=0:
			(entry.node as Control).hide()
			continue
		(entry.node as Control).show()
		(entry.value as Label).text = ("%s | %.1f%%" % [_number(counts[name]),float(parts[name])] if counts.has(name) else "%.1f%%" % float(parts[name])) if _numeric(parts[name]) else "\u2014"
		text_column.move_child(entry.node, index)
	for name: String in cache:
		if not parts.has(name):
			(cache[name].node as Control).hide()
	group.visible = not parts.is_empty()


func _named_row(parent: VBoxContainer, name: String) -> Dictionary:
	var row := HBoxContainer.new()
	row.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	row.add_theme_constant_override("separation", 10)
	parent.add_child(row)
	var caption := _label(name)
	caption.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	caption.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	caption.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	row.add_child(caption)
	var value := _label("")
	value.custom_minimum_size.x = 64
	value.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	value.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	row.add_child(value)
	return {"node": row, "value": value}


func _update_preview(province: Dictionary) -> void:
	var terrain := str(province.get("terrain", ""))
	var vegetation := str(province.get("vegetation", ""))
	var path := _terrain_art(terrain, vegetation)
	_preview.show()
	if path != _image_path:
		_image_path = path
		_image.texture = _asset(path) if not path.is_empty() else null
	if _missing_image==null:_missing_image=missing_art_label(_image)
	_missing_image.visible=_image.texture==null
	_missing_image.text="Missing texture\n"+_art_token(terrain)+"-"+_art_token(vegetation)+".png"
	_missing_image.tooltip_text="res://Assets/ui/terrain/"+_art_token(terrain)+"-"+_art_token(vegetation)+".png"
	_image.tooltip_text = "%s · %s" % [terrain, vegetation]

func _update_environment_icons(province: Dictionary, prior: Dictionary = {}) -> void:
	for kind: String in _environment_icons:
		var value := str(province.get(kind, "Not simulated (TODO)"))
		if prior.is_empty() or value != str(prior.get(kind, "Not simulated (TODO)")):
			var path := "res://Assets/ui/location_icons/"+kind+"/"+_art_token(value)+".png"
			_environment_icons[kind].texture = _asset(path) if FileAccess.file_exists(path) else _asset("res://Assets/ui/location_icons/"+kind+".png")
		elif kind != "weather" and kind != "climate":
			continue
		var definition: Dictionary = _tooltip_catalog.get(kind, {})
		_environment_icons[kind].tooltip_text = "%s: %s\n%s\n%s" % [kind.capitalize(), value,
			definition.get("description", ""), definition.get("values", {}).get(value, "")]
		if kind == "weather" and province.has("weather_effects"):
			var effects: Dictionary = province.weather_effects
			_environment_icons[kind].tooltip_text += "\nTravel time x%.2f | Battle x%.2f | Production x%.2f\nSupply x%.2f | Daily attrition risk +%.2f%% (casualties monthly)" % [effects.movement, effects.battle, effects.production, effects.supply, float(effects.attrition)*100]
		if kind == "climate": _environment_icons[kind].tooltip_text += "\nSeason: " + str(province.get("season", "Unknown"))

func _update_capital_icon(province: Dictionary) -> void:
	if _capital_icon == null or host == null: return
	var owner := str(province.get("owner", "Neutral"))
	var id := str(province.get("id", ""))
	var nation: Dictionary = host.state.get("countries", {}).get(owner, {})
	_capital_icon.visible = not id.is_empty() and owner != "Neutral" and str(nation.get("capital", "")) == id and int(host.world_map.data.visibility.get(id, 0)) == 2
	_capital_icon.tooltip_text = "Capital of " + str(nation.get("short_name", nation.get("name", "")))

func _sync_titles(province: Dictionary) -> void:
	var roles := {"Ownership": {str(province.get("owner", "Neutral")): {}}, "Cores": province.get("cores", {}), "Claims": province.get("claims", {})}
	var owner := str(province.get("owner", "Neutral"))
	var controller := str(province.get("controller", owner))
	if controller != owner: roles.Ownership[controller] = {"occupation_since": province.get("occupation_since", "Unknown")}
	for role: String in roles:
		var entries: Dictionary = roles[role]
		if _title_cache.get(role) == entries:
			for old_button: Node in _title_rows[role].get_children():
				if old_button is Button and old_button.has_meta("deadline"):
					old_button.tooltip_text=str(old_button.get_meta("base_tooltip"))+"\nExpires: "+preload("res://ui/campaign_date.gd").expires(int(old_button.get_meta("deadline")),host.state)
			continue
		_title_cache[role] = entries.duplicate(true)
		var row: HFlowContainer = _title_rows[role]
		for child: Node in row.get_children():
			row.remove_child(child)
			child.queue_free()
		row.visible = role == "Ownership" or not entries.is_empty()
		row.add_child(_label("Owned / occupied" if role == "Ownership" else role))
		for tag: String in entries:
			if role == "Ownership" and tag != owner: row.add_child(_label("/"))
			var button := Button.new()
			button.custom_minimum_size = Vector2(50, 30)
			button.icon = _asset("res://Assets/flags/countries/" + tag + ".png")
			button.expand_icon = true
			button.add_theme_constant_override("icon_max_width", 28)
			if button.icon == null: button.text = tag
			var dated: Variant = entries[tag]
			var nation: Dictionary = host.state.get("countries",{}).get(tag,{}) if host!=null else {}
			var caption := str(nation.get("short_name",nation.get("name",tag)))
			button.tooltip_text = caption if caption==tag else caption+"  ("+tag+")"
			if tag!="Neutral": button.tooltip_text += "\nClick to focus. Shift + right-click for diplomacy."
			if dated is Dictionary:
				if dated.has("occupation_since"): button.tooltip_text += "\nOccupied since day " + str(dated.occupation_since)
				if dated.has("since_day"): button.tooltip_text += "\nSince day " + str(dated.since_day)
				if role == "Claims": button.tooltip_text += "\n"+["Weak","Standard","Strong"][clampi(int(dated.get("quality",2))-1,0,2)]+" claim"
				if dated.has("expires_day") and dated.expires_day != null:
					button.set_meta("base_tooltip",button.tooltip_text);button.set_meta("deadline",int(dated.expires_day))
					button.tooltip_text += "\nExpires: " + preload("res://ui/campaign_date.gd").expires(int(dated.expires_day),host.state)
				elif role in ["Cores", "Claims"]: button.tooltip_text += "\nNo expiry"
			button.pressed.connect(func(): nation_focus.emit(tag))
			button.gui_input.connect(func(event: InputEvent):
				if event is InputEventMouseButton and event.pressed and event.button_index == MOUSE_BUTTON_RIGHT and event.shift_pressed:
					nation_diplomacy.emit(tag)
					button.accept_event())
			row.add_child(button)


static func _art_token(value: String) -> String:
	return value.strip_edges().to_lower().replace("_", "-").replace(" ", "-").replace("grasslands", "grassland").replace("wetlands", "wetland")

static func _terrain_art(terrain: String, vegetation: String) -> String:
	var land := _art_token(terrain)
	var cover := _art_token(vegetation)
	if land.contains("/") or land.contains("\\") or land.contains("..") or cover.contains("/") or cover.contains("\\") or cover.contains(".."): return ""
	var key := land + "-" + cover
	if _art_cache.has(key): return str(_art_cache[key])
	if _art_catalog.is_empty():
		for filename: String in DirAccess.get_files_at(ART_DIRECTORY):
			if filename.get_extension().to_lower() == "png":
				_art_catalog[_art_token(filename.get_basename())] = ART_DIRECTORY + filename
	var path := str(_art_catalog.get(key, ""))
	_art_cache[key] = path
	return path

func _tint_income(net: float) -> void:
	var ink := Color("#c8ec95") if net >= 0 else Color("#ffb198")
	if not _image_dark: ink = Color("#264518") if net >= 0 else Color("#82201a")
	if _net_jump.get_theme_color("font_color") != ink:
		_net_jump.add_theme_color_override("font_color",ink)

func set_image_theme(dark: bool) -> void:
	_image_dark = dark
	if _image_frame == null: return
	_image_frame.border_color = Color("#d9ad62") if dark else Color("#78634c")
	_image_frame.bg_color = Color("#b9a98a") if dark else Color("#cec5b6")
	if _net_jump!=null and _net_jump.visible:
		_tint_income(float(_last_view.get("economy",{}).get("net",0)))


static func _asset(path: String) -> Texture2D:
	path = preload("res://ui/asset_paths.gd").canonical(path)
	if _texture_cache.has(path):
		return _texture_cache[path] as Texture2D
	var texture: Texture2D
	if ResourceLoader.exists(path):
		texture = load(path) as Texture2D
	if texture == null and FileAccess.file_exists(path):
		var image := Image.load_from_file(path)
		if image != null and not image.is_empty():
			texture = ImageTexture.create_from_image(image)
	if texture != null:
		_asset_loads += 1
		if _texture_cache.size() >= 12:
			_texture_cache.erase(_texture_cache.keys()[0])
	_texture_cache[path] = texture
	return texture


static func _numeric(value: Variant) -> bool:
	return value is int or value is float


static func _number(value: Variant, decimals: int = 0) -> String:
	if not _numeric(value):
		return "—"
	if decimals > 0:
		return ("%." + str(decimals) + "f") % float(value)
	var text := str(int(value))
	var grouped := ""
	for index in text.length():
		if index > 0 and (text.length() - index) % 3 == 0 and text[index - 1] != "-":
			grouped += " "
		grouped += text[index]
	return grouped


static func _text(value: Variant) -> String:
	return "—" if value == null or str(value).is_empty() else str(value)


func _restore_scroll(position: int, revision: int) -> void:
	if revision == _revision:
		_scroll.scroll_vertical = position


func get_debug_stats() -> Dictionary:
	return {"render_count": _render_count, "texture_loads": _asset_loads, "terrain_path": _image_path, "preview_height": _preview.size.y if _built else 0.0}

static func missing_art_label(parent: Control) -> Label:
	var label:=Label.new();label.name="MissingImageFilename";parent.add_child(label)
	label.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	label.offset_left=8;label.offset_right=-8;label.offset_top=34;label.offset_bottom=-8
	label.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER;label.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
	label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;label.add_theme_font_size_override("font_size",13)
	label.add_theme_color_override("font_color",INK);label.mouse_filter=Control.MOUSE_FILTER_IGNORE
	return label

func _set_impassable(impassable: bool, details_only: bool = false) -> void:
	if impassable or details_only:_tabs.current_tab=0
	for index in range(1,_tabs.get_tab_count()):_tabs.set_tab_hidden(index,impassable or details_only)
	_set_details_actions(_pages.Details,impassable)

func _set_details_actions(node: Node,hidden: bool) -> void:
	for child: Node in node.get_children():
		if child is BaseButton:
			if hidden and not child.has_meta("impassable_visibility"):child.set_meta("impassable_visibility",child.visible)
			if hidden:child.hide()
			elif child.has_meta("impassable_visibility"):
				child.visible=child.get_meta("impassable_visibility");child.remove_meta("impassable_visibility")
		_set_details_actions(child,hidden)
