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
 body.custom_minimum_size=Vector2(760,350)
 var columns:=HBoxContainer.new();columns.add_theme_constant_override("separation",18);body.add_child(columns)
 var left:=VBoxContainer.new();left.size_flags_horizontal=Control.SIZE_EXPAND_FILL;columns.add_child(left)
 var right:=VBoxContainer.new();right.custom_minimum_size.x=240;columns.add_child(right)
 var person: Dictionary=result.person
 var portrait:=TextureRect.new();portrait.texture=Art.portrait(person);portrait.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;portrait.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED;portrait.custom_minimum_size=Vector2(150,160);left.add_child(portrait)
 app._label(left,"%s | age %d | %s" % [person.name,int(person.age)," / ".join(person.get("roles",[]))])
 app._label(left,"ADM %d | DIP %d | MIL %d | Legitimacy %.1f%%" % [person.skills.administrative,person.skills.diplomatic,person.skills.military,float(person.get("legitimacy",100))])
 app._label(left,"Personal ambition: "+str(person.get("life_goal","Leave a respected legacy"))).autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 app._label(left,"Traits: "+(", ".join(person.get("traits",[])) if not person.get("traits",[]).is_empty() else "None recorded"))
 var strip:=Modifiers.new();left.add_child(strip);strip.configure(app,"character",id)
 app._label(left,"Consort")
 var partner: String=str(person.get("partner",""))
 if result.related.has(partner):_person_link(left,app,result.related[partner])
 else:app._label(left,"None")
 app._label(left,"Children")
 for child: String in result.get("children",[]):_person_link(left,app,result.related[child])
 if result.get("children",[]).is_empty():app._label(left,"None")
 app._label(right,"Retainers").add_theme_font_size_override("font_size",20)
 for retainer: String in result.get("retainers",[]):_person_link(right,app,result.related[retainer])
 if result.get("retainers",[]).is_empty():app._label(right,"None recorded")
 preload("res://ui/popup_layout.gd").show_body(body)
