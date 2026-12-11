extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const Province=preload("res://ui/province_inspector.gd")
var app: Control
var image: TextureRect
var frame: PanelContainer
var summary: Label
var cards: VBoxContainer
var rows: Dictionary={}
static var art_catalog: Dictionary={}
var image_path: String=""
var missing_image: Label

func configure(host: Control) -> void:
	app=host;name="ArmyInspector";theme=preload("res://ui/campaign_style.gd").parchment_theme()
	frame=PanelContainer.new();add_child(frame)
	var border:=StyleBoxFlat.new();border.set_border_width_all(2);border.border_color=Color("#d9ad62");border.bg_color=Color("#b9a98a");frame.add_theme_stylebox_override("panel",border)
	image=TextureRect.new();image.name="ArmyImage";image.custom_minimum_size.y=Province.PREVIEW_HEIGHT;image.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;image.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED;frame.add_child(image)
	missing_image=Province.missing_art_label(image)
	summary=app._label(self);summary.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	var actions:=HFlowContainer.new();actions.name="ArmyActions";add_child(actions)
	app._army_order_buttons.append(app._button(actions,"Replenish lead",func():app._act("replenish",{"army":app.selected_army}),false))
	app._army_order_buttons.append(app._button(actions,"Retreat lead",func():app._act("retreat",{"army":app.selected_army}),false))
	var stop: Button=app._button(actions,"Stop Movement",app._stop_selected_armies,false);stop.name="StopMovement";app._army_order_buttons.append(stop)
	app._army_order_buttons.append(app._button(actions,"Generals",app._open_generals,false))
	app._army_order_buttons.append(app._button(actions,"Army Commands",app._open_army_commands,false))
	cards=VBoxContainer.new();cards.name="SelectedArmyCards";add_child(cards)

static func expected_art(year: int,region: String) -> String:
	var period: String="early" if year<1480 else "middle" if year<=1560 else "late"
	var token: String=region.strip_edges().to_lower().replace(" ","_").replace("-","_")
	return period+"_"+token+"_army.png"

static func art_path(year: int,region: String) -> String:
	if art_catalog.is_empty():
		for file: String in DirAccess.get_files_at("res://assets/ui/armies"):
			if file.get_extension().to_lower()=="png":art_catalog[file.to_lower()]="res://assets/ui/armies/"+file
	return str(art_catalog.get(expected_art(year,region),""))

func show_selection(selected: Array) -> void:
	var active: Dictionary={}
	if selected.is_empty():return
	var first: Dictionary=selected[0]
	var tag: String=str(first.get("owner",""));var capital: String=str(app.state.countries.get(tag,{}).get("capital",""))
	var region: String=str(app.world_map.data.provinces.get(capital,{}).get("region",""))
	var path:=art_path(int(app.state.date.year),region)
	if path!=image_path:image_path=path;image.texture=Province._asset(path) if not path.is_empty() else null
	missing_image.visible=image.texture==null
	missing_image.text="Missing image:\nassets/ui/armies/"+expected_art(int(app.state.date.year),region)
	image.tooltip_text="Army of "+tag+" | Capital region: "+region
	frame.get_theme_stylebox("panel").border_color=Color("#d9ad62") if app.dark_theme else Color("#78634c")
	summary.text="%d selected %s" % [selected.size(),"army" if selected.size()==1 else "armies"]
	for army: Dictionary in selected:
		var id: String=str(army.id);active[id]=true
		if not rows.has(id):
			var panel:=PanelContainer.new();cards.add_child(panel)
			var outline:=StyleBoxFlat.new();outline.bg_color=Color("#e5ddcd");outline.border_color=Color("#b69c70");outline.set_border_width_all(1);outline.content_margin_left=8;outline.content_margin_right=8;outline.content_margin_top=6;outline.content_margin_bottom=6;panel.add_theme_stylebox_override("panel",outline)
			var label:=Label.new();label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;panel.add_child(label);rows[id]={"panel":panel,"label":label}
		var known: bool=bool(army.get("known_strength",false)) or army.get("owner")==app.state.player_tag
		var lines: PackedStringArray=[str(army.get("name",id))+" - "+str(army.owner),"Status: "+str(army.get("status",""))]
		if army.has("target") and not str(army.target).is_empty():
			var destination: String=str(app.world_map.data.provinces.get(str(army.target),{}).get("name",army.target))
			var final_id: String=str(army.get("movement",{}).get("destination",army.target))
			var final_name: String=str(app.world_map.data.provinces.get(final_id,{}).get("name",final_id))
			lines.append("Moving to: "+final_name)
			if final_id!=str(army.target):lines.append("Next province: "+destination)
			if known and army.get("movement",{}).has("arrival_day"):lines.append("Next arrival: %d days" % maxi(0,int(army.movement.arrival_day)-int(app.state.day)))
		if known:
			lines.append("%d men | Formation: %s" % [army.get("men",0),army.get("formation","line")])
			var leader: String=str(army.get("general_id",""));var general: String="None"
			if not leader.is_empty():
				general=leader
				for person: Dictionary in Native.invoke("persons",{"country":army.owner}).get("persons",{}).values():
					if person.get("leader_id")==leader:general=str(person.name)+" (age %d)" % person.age;break
			lines.append("General: "+general)
			for regiment: Dictionary in army.get("regiments",[]):lines.append("%s: %d men | Morale %.0f%% | Fortitude %.0f%%" % [regiment.unit,regiment.men,float(regiment.get("morale",1))*100,float(regiment.get("fortitude",1))*100])
		else:lines.append("Troops: Unknown\nComposition: Unknown\nGeneral: Unknown")
		rows[id].label.text="\n".join(lines)
	for id: String in rows.keys():
		if not active.has(id):rows[id].panel.queue_free();rows.erase(id)
