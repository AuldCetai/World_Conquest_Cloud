extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const Person=preload("res://ui/character_card.gd")
var pool_kind := "ronin"
var app: Control
var last_day:=-1
var queued:=false
func configure(host: Control, kind := "ronin") -> void:
 pool_kind=kind
 app=host;name="Mercenaries" if kind=="mercenary" else "Ronins";refresh()
func _process(_delta: float) -> void:
 if is_visible_in_tree() and not queued and int(app.state.get("day",0))!=last_day:
  queued=true;app._after_day(self,refresh)
func refresh() -> void:
 queued=false;last_day=int(app.state.get("day",0))
 for child in get_children():remove_child(child);child.queue_free()
 var result:=Native.invoke("ronins")
 app._label(self,"Mercenary companies" if pool_kind=="mercenary" else "Displaced retainers").add_theme_font_size_override("font_size",20)
 var text: Label=app._label(self,"Hire for gold or promise to restore the origin clan. All companies muster at your secure capital. Negative opinion prevents a promise contract.")
 text.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 var companies: Array=result.get("companies",[]).duplicate()
 companies.sort_custom(func(a: Dictionary,b: Dictionary):return str(a.get("employer","")).is_empty() and not str(b.get("employer","")).is_empty())
 for company: Dictionary in companies:
  if str(company.get("kind","ronin"))!=pool_kind:continue
  var box:=PanelContainer.new();box.name=str(company.id);add_child(box)
  box.add_theme_stylebox_override("panel",preload("res://ui/title_style.gd").plate("#e4d7b6","#aa9671",1,8))
  var content:=VBoxContainer.new();box.add_child(content)
  var employer: String=str(company.get("employer",""))
  var label: Label=app._label(content,"%s | %s | %d men" % [company.name,company.origin_name,int(company.men)])
  label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
  var general: Label=app._label(content,"Commander: "+str(company.get("commander","")))
  var leader: String=str(company.get("leader",""))
  general.tooltip_text="Right-click to inspect the commander."
  general.gui_input.connect(func(event: InputEvent):
   if event is InputEventMouseButton and event.pressed and event.button_index==MOUSE_BUTTON_RIGHT:
    app._after_day(self,func():
     var current:=Native.invoke("ronins")
     for entry: Dictionary in current.get("companies",[]):
      if str(entry.leader)==leader:Person.open(app,str(entry.get("person_id","")))))
  if employer.is_empty():
   var quote: Dictionary=company.quote
   var row:=HFlowContainer.new();content.add_child(row)
   var gold: Button=app._button(row,"Hire: %.2f gold" % float(quote.gold),func():await app._act("hire_ronin",{"company":str(company.id),"contract":"gold"});refresh())
   gold.disabled=not quote.can_gold
   gold.tooltip_text="Opinion %d. Base cost +4%% per negative opinion point (+400%% at -100), +5%% per Infamy. Total multiplier %.2fx. Requires an owned, controlled capital." % [int(quote.opinion),float(quote.multiplier)]
   var promise: Button=app._button(row,"Promise",func():await app._act("hire_ronin",{"company":str(company.id),"contract":"promise"});refresh())
   promise.disabled=not quote.can_promise
   promise.visible=company.get("allows_promise",pool_kind=="ronin")
   var targets: Array=company.get("promise_targets",[])
   promise.tooltip_text="Nonnegative opinion required. Restore a held origin core within 12 months or lose the company."
   for i in mini(5,targets.size()):promise.tooltip_text+="\n"+str(targets[i].name)
   if targets.size()>5:promise.tooltip_text+="\n...and %d more" % (targets.size()-5)
  else:
   var row:=HBoxContainer.new();content.add_child(row)
   var flag:=TextureButton.new();flag.custom_minimum_size=Vector2(38,26);flag.ignore_texture_size=true;flag.stretch_mode=TextureButton.STRETCH_KEEP_ASPECT_CENTERED
   flag.texture_normal=app._texture(str(app.state.countries.get(employer,{}).get("flag_texture",app.map_catalog.countries.get(employer,{}).get("flag_texture",""))))
   flag.tooltip_text=str(app.state.countries.get(employer,{}).get("short_name",employer));row.add_child(flag)
   flag.pressed.connect(func():app._open_nation_management("Diplomacy",employer))
   app._label(row,"Contracted by "+str(app.state.countries.get(employer,{}).get("short_name",employer))+" - "+str(company.get("contract","")))
   if int(company.get("deadline_month",-1))>=0 and not company.get("restored",false):app._label(content,"Restoration due: month %d" % int(company.deadline_month))
