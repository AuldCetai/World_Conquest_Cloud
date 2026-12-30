extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const S=preload("res://ui/economy_style.gd")
var app: Control
func configure(host: Control) -> void:
 app=host;name="National Ideas";theme=S.make_theme();refresh()
func refresh() -> void:
 for child in get_children():remove_child(child);child.queue_free()
 var response:=Native.invoke("national_ideas")
 show_data(response)
func show_data(response: Dictionary) -> void:
 if not response.get("ok",false):app._label(self,"National ideas experiment is disabled.");return
 var model:Dictionary=response.model
 app._label(self,"Starter idea: "+str(model.get("starter","Landholders"))).add_theme_font_size_override("font_size",22)
 var descriptions:={"Stewards":"+1 ruler legitimacy each year","Mariners":"+8 gold each year","Wardens":"+200 manpower each year, up to capacity","Scholars":"+75 research points each year","Landholders":"+4 gold and +1 prestige each year"}
 app._label(self,str(descriptions.get(model.get("starter",""),"")))
 app._label(self,"Every second Administrative technology offers three ideas. Choices are fixed once offered. Technologies, laws, government and Values weight the draw.").autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 var catalog:Dictionary={}
 for idea:Dictionary in response.catalog.get("ideas",[]):catalog[str(idea.id)]=idea
 for id:String in model.get("chosen",[]):
  var label: Label=app._label(self,"Adopted: "+str(catalog.get(id,{}).get("name",id)));label.tooltip_text=_effects(catalog.get(id,{}))
 var row:=HBoxContainer.new();row.add_theme_constant_override("separation",10);add_child(row)
 for id:String in model.get("offers",[]):
  var idea:Dictionary=catalog.get(id,{})
  var frame:=S.panel("field");frame.custom_minimum_size.x=215;frame.size_flags_horizontal=Control.SIZE_EXPAND_FILL;row.add_child(frame)
  var card:=VBoxContainer.new();frame.add_child(card)
  var art:=TextureRect.new();art.texture=load(str(idea.get("art",""))) as Texture2D;art.expand_mode=TextureRect.EXPAND_IGNORE_SIZE;art.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED;art.custom_minimum_size=Vector2(205,145);card.add_child(art)
  app._label(card,str(idea.get("name",id))).add_theme_font_size_override("font_size",19)
  var effects: Label=app._label(card,_effects(idea));effects.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
  var choose: Button=app._button(card,"Adopt",func():await app._act("choose_national_idea",{"idea":id});refresh())
  choose.tooltip_text=_effects(idea)
 if model.get("offers",[]).is_empty():app._label(self,"Next choice unlocks at the next even Administrative technology level.")
static func _effects(idea: Dictionary) -> String:
 var lines:=PackedStringArray()
 for key:String in idea.get("effects",{}):
  var value:float=idea.effects[key]
  lines.append(key.replace("_"," ").capitalize()+": "+("%+.0f%%"%((value-1)*100) if "multiplier" in key else "%+.0f%%"%(value*100) if key in ["weapon_output","army_effectiveness"] else str(value)))
 var names := {"progress":["Traditionalism","Modernization"],"society":["Individualism","Communalism"],"commerce":["Free Market","Isolationism"],"authority":["Free Subjects","Serfdom"]}
 for key:String in idea.get("values",{}):
  var tier:=int(idea.values[key])
  lines.append(str(names.get(key,[key,key])[1 if tier>0 else 0])+": +%d tier"%absi(tier))
 return "\n".join(lines)
