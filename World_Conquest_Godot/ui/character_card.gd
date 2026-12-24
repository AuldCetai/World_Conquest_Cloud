extends RefCounted
const Native=preload("res://ui/native_campaign.gd")
const Modifiers=preload("res://ui/modifier_strip.gd")
const Art=preload("res://ui/japan_house_art.gd")
static func bind_person(control: Control, app: Control, id: String) -> void:
 control.mouse_filter=Control.MOUSE_FILTER_STOP
 control.set_meta("character_id",id)
 if control.has_meta("character_click_bound"):return
 control.set_meta("character_click_bound",true)
 control.gui_input.connect(func(event: InputEvent):
  if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_RIGHT:
   control.accept_event();app._after_day(app,func():open(app,str(control.get_meta("character_id","")))))
static func _person_link(parent: Control, app: Control, person: Dictionary) -> void:
 var button: Button=app._button(parent,str(person.get("name","Unknown")),func():open(app,str(person.id)))
 button.tooltip_text="Age %d | ADM %d DIP %d MIL %d. Right-click for character details." % [int(person.get("age",0)),int(person.skills.administrative),int(person.skills.diplomatic),int(person.skills.military)]
 bind_person(button,app,str(person.id))
static func open(app: Control, id: String) -> void:
 if id.is_empty():return
 var result:=Native.invoke("character",{"person":id})
 if not result.get("ok",false):return
 var previous:=app.get_node_or_null("CharacterCard")
 if is_instance_valid(previous):previous.hide();app.remove_child(previous);previous.queue_free()
 var body: VBoxContainer=app._dialog(str(result.person.name))
 var ancestor: Node=body.get_parent()
 while not ancestor is Window:ancestor=ancestor.get_parent()
 var dialog: Window=ancestor
 dialog.name="CharacterCard";dialog.set_meta("person_id",id)
 body.custom_minimum_size=Vector2(minf(1040,app.get_window().get_visible_rect().size.x-90),350)
 var columns:=HBoxContainer.new();columns.name="CharacterColumns";columns.add_theme_constant_override("separation",10);body.add_child(columns)
 var left:=_column(columns,"Character",280)
 var retainers:=_column(columns,"Retainers",180)
 var traits:=_column(columns,"Traits",170)
 var modifier_column:=VBoxContainer.new();modifier_column.name="CharacterModifiers";modifier_column.custom_minimum_size.x=180;modifier_column.size_flags_horizontal=Control.SIZE_EXPAND_FILL;columns.add_child(modifier_column)
 var person: Dictionary=result.person
 var portrait:=TextureRect.new()
 if app.state.get("id","")=="japan_1400":portrait.texture=Art.portrait(person)
 portrait.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;portrait.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED;portrait.custom_minimum_size=Vector2(150,160);left.add_child(portrait)
 var identity: Label=app._label(left,"%s | age %d | %s" % [person.name,int(person.age)," / ".join(person.get("roles",[]))]);identity.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 app._label(left,"ADM %d | DIP %d | MIL %d\nLegitimacy %.1f%%" % [person.skills.administrative,person.skills.diplomatic,person.skills.military,float(person.get("legitimacy",100))])
 app._label(left,"Personal ambition: "+str(person.get("life_goal","Leave a respected legacy"))).autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 app._label(left,"Consort")
 var partner: String=str(person.get("partner",""))
 if result.related.has(partner):_person_link(left,app,result.related[partner])
 else:app._label(left,"None")
 app._label(left,"Children")
 for child: String in result.get("children",[]):_person_link(left,app,result.related[child])
 if result.get("children",[]).is_empty():app._label(left,"None")
 for retainer: String in result.get("retainers",[]):_person_link(retainers,app,result.related[retainer])
 if result.get("retainers",[]).is_empty():app._label(retainers,"None recorded")
 for trait_entry in person.get("traits",[]):
  var row:=HBoxContainer.new();traits.add_child(row)
  var icon:=TextureRect.new();icon.texture=Modifiers.texture("character");icon.custom_minimum_size=Vector2(28,28);icon.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;row.add_child(icon)
  var label: Label=app._label(row,("Trained "+app._agent_role_name("adventurer",str(person.get("country",""))) if str(trait_entry)=="trained_adventurer" else str(trait_entry).replace("_"," ").capitalize()));label.size_flags_horizontal=Control.SIZE_EXPAND_FILL;label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
  var tip := trait_tooltip(str(trait_entry), label.text)
  for control: Control in [row, icon, label]:
   control.mouse_filter=Control.MOUSE_FILTER_STOP
   control.tooltip_text=tip
 if person.get("traits",[]).is_empty():app._label(traits,"None recorded")
 var strip:=Modifiers.new();modifier_column.add_child(strip);strip.configure(app,"character",id)
 preload("res://ui/popup_layout.gd").show_body(body)

static func trait_tooltip(id: String, caption: String) -> String:
 return caption + "\n" + str({"marksman":"Talent: +1 Fire (maximum 6), already included in this general's skills.","shock_specialist":"Talent: +1 Shock (maximum 6), already included in this general's skills.","pathfinder":"Talent: +1 Maneuver (maximum 6), already included in this general's skills.","besieger":"Talent: +1 Siege (maximum 6), already included in this general's skills.","bold":"A bold temperament. Personality is descriptive for now.","patient":"A patient temperament. Personality is descriptive for now.","cautious":"A cautious temperament. Personality is descriptive for now.","resolute":"A resolute temperament. Personality is descriptive for now.","trained_adventurer":"Trained for exploration, colonization, claims, espionage and sabotage. Available assignments depend on local requirements.","trained_merchant":"Trained for market attraction, improving relations and local supply.","trained_priest":"Trained for conversion, reducing local unrest and improving infrastructure."}.get(id,"A recorded personal trait. No additional numerical effect is defined."))

static func _column(parent: Control, title: String, width: float) -> VBoxContainer:
 var frame:=PanelContainer.new();frame.name=title;frame.custom_minimum_size.x=width;frame.size_flags_horizontal=Control.SIZE_EXPAND_FILL;parent.add_child(frame)
 var border:=StyleBoxFlat.new();border.bg_color=Color("#eee0c5");border.border_color=Color("#b7a785");border.set_border_width_all(1);border.set_content_margin_all(9);frame.add_theme_stylebox_override("panel",border)
 var column:=VBoxContainer.new();frame.add_child(column)
 var label:=Label.new();label.text=title;column.add_child(label);column.add_child(HSeparator.new());return column
