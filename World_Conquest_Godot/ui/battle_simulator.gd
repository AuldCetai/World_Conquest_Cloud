extends Control
## Standalone native combat laboratory; no campaign is started or loaded.
const Native = preload("res://ui/native_campaign.gd")
var armies: Array[Dictionary] = []
var options: Dictionary = {}
var result_text := RichTextLabel.new()
var last_result: Dictionary = {}
var export_button := Button.new()

func _ready() -> void:
	get_window().title = "World Conquest - Japan Battle Simulator"
	theme = preload("res://ui/campaign_style.gd").parchment_theme()
	# Tooltips always use white text, regardless of the main panel theme.
	theme.set_color("font_color","TooltipLabel",Color.WHITE)
	set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	var background := ColorRect.new()
	background.color=Color("#e7dcc1")
	background.mouse_filter=MOUSE_FILTER_IGNORE
	background.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	add_child(background)
	var margin := MarginContainer.new()
	margin.set_anchors_and_offsets_preset(PRESET_FULL_RECT)
	for side: String in ["left","right","top","bottom"]: margin.add_theme_constant_override("margin_"+side,12)
	add_child(margin)
	var body := VBoxContainer.new(); margin.add_child(body)
	_label(body,"Japan Battle Simulator - current native Fire/Shock rules",22)
	_label(body,"Disposable armies only. All troop types can be tested, including locked units. Results never change a campaign.",14)
	var settings := HFlowContainer.new(); body.add_child(settings)
	_number(settings,options,"seed","Seed",252,1,1000000000)
	_number(settings,options,"days","Max days",120,1,180)
	var map := Native.read_json("res://data/scenarios/japan_1400/campaign.json")
	var places := OptionButton.new(); places.name="BattleProvince"; options.province=places
	for id: String in map.provinces:
		var p: Dictionary = map.provinces[id]
		if p.get("water",false) or p.get("impassable",false): continue
		places.add_item(str(p.name)); places.set_item_metadata(places.item_count-1,id)
		if id=="JPN-000632": places.select(places.item_count-1)
	settings.add_child(places)
	_choice(settings,"terrain",["Plains","Hills","Highlands","Mountains","Marshland","Savanna","Desert"],"Terrain")
	_choice(settings,"vegetation",["Grassland","Farmlands","Forest","Shrubland","Wetland","Jungle","Sparse","Tundra","None"],"Vegetation")
	var climate := Native.read_json("res://data/content/world_systems.json")
	_choice(settings,"weather",climate.weather_names,"Weather")
	options.weather.select(4)
	for key: String in ["defended","fort"]:
		var check := CheckBox.new();check.text="Right side defending" if key=="defended" else "Fort"
		check.button_pressed=key=="defended"; settings.add_child(check);options[key]=check
	var actions := HBoxContainer.new();body.add_child(actions)
	var run_button := Button.new();run_button.name="SimulateBattle";run_button.text="Simulate battle";run_button.pressed.connect(simulate);actions.add_child(run_button)
	export_button.text="Export JSON report";export_button.disabled=true;export_button.pressed.connect(_export);actions.add_child(export_button)
	var columns := HSplitContainer.new();columns.size_flags_vertical=SIZE_EXPAND_FILL;body.add_child(columns)
	var input_scroll := ScrollContainer.new();input_scroll.custom_minimum_size.x=700;input_scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED;columns.add_child(input_scroll)
	var inputs := HBoxContainer.new();input_scroll.add_child(inputs)
	var roster: Array = Native.invoke("battle_simulator_catalog").get("units",[])
	for side in 2:
		var frame := PanelContainer.new();inputs.add_child(frame)
		var panel := VBoxContainer.new();frame.add_child(panel)
		_label(panel,"Left army" if side==0 else "Right army",20)
		var cfg := {}
		armies.append(cfg)
		for row: Array in [["strength","Men per regiment",200,1,200],["morale","Morale %",100,0,100],["fortitude","Fortitude %",100,1,200],["professionalism","Professionalism",0,0,100],["tradition","Tradition",0,0,100],["maintenance","Maintenance %",75,0,100],["fire","General Fire",0,0,6],["shock","General Shock",0,0,6],["maneuver","General Maneuver",0,0,6]]:
			_number(panel,cfg,row[0],row[1],row[2],row[3],row[4])
		cfg.units={}
		for unit: Dictionary in roster: _number(panel,cfg.units,str(unit.id),str(unit.name),3 if unit.id=="infantry" else 0,0,60)
	result_text.name="BattleResults";result_text.size_flags_horizontal=SIZE_EXPAND_FILL;result_text.custom_minimum_size.x=450
	result_text.text="Choose forces, terrain and a seed, then simulate.\nThe full report includes dice, formations, reserve/retreated units and final regiment states."
	columns.add_child(result_text)

func _label(parent: Control, caption: String, px := 14) -> Label:
	var label := Label.new(); label.text=caption;label.add_theme_font_size_override("font_size",px);parent.add_child(label);return label

func _number(parent: Control, dictionary: Dictionary, key: String, caption: String, value: float, minimum: float, maximum: float) -> void:
	var row := HBoxContainer.new();parent.add_child(row)
	_label(row,caption).size_flags_horizontal=SIZE_EXPAND_FILL
	var spin := SpinBox.new();spin.min_value=minimum;spin.max_value=maximum;spin.value=value;spin.custom_minimum_size.x=110
	row.add_child(spin);dictionary[key]=spin

func _choice(parent: Control, key: String, values: Array, caption: String) -> void:
	var box := VBoxContainer.new();parent.add_child(box);_label(box,caption)
	var choice := OptionButton.new();box.add_child(choice)
	for value: String in values:
		choice.add_item(value);choice.set_item_metadata(choice.item_count-1,value)
	options[key]=choice

func simulate() -> void:
	var input := Native.rules()
	input.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign.json")
	input.province=options.province.get_selected_metadata()
	input.seed=int(options.seed.value);input.days=int(options.days.value)
	input.terrain=options.terrain.get_selected_metadata()
	input.vegetation=options.vegetation.get_selected_metadata()
	input.weather=options.weather.selected;input.defended=options.defended.button_pressed;input.fort=options.fort.button_pressed
	input.sides=[]
	for config: Dictionary in armies:
		var side := {"units":{}}
		for key: String in config:
			if key=="units":
				for unit: String in config.units: side.units[unit]=int(config.units[unit].value)
			else: side[key]=config[key].value
		input.sides.append(side)
	last_result=Native.invoke("battle_simulate",input)
	export_button.disabled=not last_result.get("ok",false)
	if export_button.disabled:
		result_text.text=str(last_result.get("message","Simulation failed"));return
	var lines := PackedStringArray(["%s after %d days - seed %d" % [last_result.status,last_result.days,last_result.seed],str(last_result.terrain)+" / "+str(last_result.weather),""])
	for side: Dictionary in last_result.summary: lines.append("%s: %d -> %d men; %d casualties%s" % [side.owner,side.initial,side.survivors,side.losses,"; ROUTED" if side.routed else ""])
	lines.append("\nDaily phases")
	for day: Dictionary in last_result.battle.history: lines.append("Day %s  %s %s  losses %s" % [day.get("day","?"),day.get("round",""),day.get("phase_day",""),JSON.stringify(day.get("losses",{}))])
	for side: Dictionary in last_result.battle.sides:
		lines.append("\nFormation "+str(side.tags))
		for row: String in ["front","back","reserve","retreated"]: lines.append(row.capitalize()+": "+JSON.stringify(side[row]))
	lines.append("\nExport JSON for full daily dice, damage and regiment statistics.")
	result_text.text="\n".join(lines)

func _export() -> void:
	var dialog := FileDialog.new();dialog.file_mode=FileDialog.FILE_MODE_SAVE_FILE;dialog.access=FileDialog.ACCESS_FILESYSTEM
	dialog.filters=PackedStringArray(["*.json ; Battle simulation report"]);dialog.current_file="japan-battle-%d.json" % int(last_result.seed)
	add_child(dialog)
	dialog.file_selected.connect(func(path: String):
		var file:=FileAccess.open(path,FileAccess.WRITE)
		if file: file.store_string(JSON.stringify(last_result,"\t"))
		dialog.queue_free())
	dialog.canceled.connect(dialog.queue_free);dialog.popup_centered(Vector2i(850,500))
