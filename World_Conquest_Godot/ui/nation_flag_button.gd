extends Button
var nation: Dictionary
var catalog: Dictionary

func _ready() -> void:
	tooltip_text = str(nation.get("name", ""))
	if icon == null: text = str(nation.get("tag", "?"))

func _make_custom_tooltip(_text: String) -> Object:
	var box := VBoxContainer.new()
	box.custom_minimum_size.x = 360
	box.size.x = 360
	var rules: Dictionary = preload("res://ui/native_campaign.gd").read_json("res://data/content/recommended_nations.json").get("nations", {})
	var data: Dictionary = rules.get(str(nation.tag), {})
	var title := Label.new(); title.text = str(nation.name) + " - 1400"; box.add_child(title)
	var situation := Label.new(); situation.custom_minimum_size.x = 340
	situation.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	situation.text = str(data.get("situation", "Consolidate your realm and manage neighboring powers."))
	if nation.get("region_pack","") in ["frontier","southern"]: situation.text = nation.historical_context
	var owned := 0
	for province: Dictionary in catalog.provinces.values():
		if province.get("owner") == nation.tag and province.get("habitable", false): owned += 1
	situation.text += "\n%d inhabited provinces. Capital: %s." % [owned, catalog.provinces.get(str(nation.get("capital", "")), {}).get("name", "Unknown")]
	box.add_child(situation)
	var space := PanelContainer.new(); space.custom_minimum_size = Vector2(340, 70)
	var border := StyleBoxFlat.new(); border.bg_color = Color("#17212b"); border.border_color = Color("#78634c"); border.set_border_width_all(1)
	space.add_theme_stylebox_override("panel", border); box.add_child(space)
	var feature := Label.new()
	feature.custom_minimum_size.x = 340
	if nation.get("region_pack","") in ["frontier","southern"]:
		feature.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		feature.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
		var view := TextureRect.new()
		view.texture = preload("res://ui/frontier_art.gd").landscape(nation.local_style)
		view.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		view.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		view.custom_minimum_size = Vector2(340,130)
		box.add_child(view)
		box.move_child(view,1)
		feature.text = "%s\n%s   ·   %s" % [nation.starting_ruler,nation.primary_culture,nation.primary_religion]
	elif catalog.get("id","")=="japan_1400":
		var roles: Dictionary=preload("res://ui/native_campaign.gd").invoke("clan_origins",{"tags":[nation.tag]}).get("entries",{})
		var profile: Dictionary=roles.get(nation.tag,{})
		var art:=TextureRect.new()
		art.texture=preload("res://ui/japan_house_art.gd").scene({"Stewards":1,"Mariners":7,"Wardens":4,"Scholars":3}.get(profile.get("origin",""),0))
		art.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
		art.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
		art.custom_minimum_size=Vector2(340,105)
		box.add_child(art)
		box.move_child(art,1)
		feature.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
		feature.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
		feature.text=str(profile.get("origin","Household"))+"\n"+str(profile.get("benefit","Review the household with F9."))
	else:
		feature.text=str(data.get("unique_content", "Unique content (TODO)"))
	space.add_child(feature)
	var content := Label.new()
	content.custom_minimum_size.x = 340
	content.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	content.text = preload("res://ui/nation_content.gd").tooltip(catalog,nation)
	var starter: Dictionary=preload("res://ui/native_campaign.gd").read_json("res://data/content/national_ideas_experimental.json").get("starters",{})
	content.text+="\nStarter idea: "+str(starter.get(nation.tag,"Landholders"))
	box.add_child(content)
	preload("res://ui/campaign_style.gd").white_tooltip(box)
	var scroll := ScrollContainer.new()
	scroll.horizontal_scroll_mode = ScrollContainer.SCROLL_MODE_DISABLED
	scroll.custom_minimum_size.x = 360
	scroll.add_child(box)
	box.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	scroll.set_script(preload("res://ui/bounded_tooltip.gd"))
	return preload("res://ui/tooltip_numbers.gd").panel(scroll)
