extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const S=preload("res://ui/economy_style.gd")
var app:Control
func configure(host:Control) -> void:
 app=host;name="Army Supplies";theme=S.make_theme();size_flags_vertical=SIZE_EXPAND_FILL;refresh()
func _label(parent:Node,value:String,bold:=false) -> Label:
 var label:=S.label(value,17,S.GOLD if bold else Color.WHITE,bold);parent.add_child(label);label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;return label
func _table(parent:Node,title:String,headers:Array) -> GridContainer:
 _label(parent,title,true)
 var grid:=GridContainer.new();grid.columns=headers.size();grid.size_flags_horizontal=SIZE_EXPAND_FILL;grid.add_theme_constant_override("h_separation",2);grid.add_theme_constant_override("v_separation",2);parent.add_child(grid)
 for header:String in headers:_cell(grid,header,"",true)
 return grid
func _cell(grid:GridContainer,value:String,tip:String,header:=false) -> Label:
 var box:=S.panel("field" if header else "alternate");box.size_flags_horizontal=SIZE_EXPAND_FILL;grid.add_child(box)
 var label:=S.label(value,16,S.GOLD if header else Color.WHITE,header);label.clip_text=true;label.custom_minimum_size=Vector2(90,25);box.add_child(label);label.tooltip_text=tip;box.tooltip_text=tip;return label
func _sources(rows:Array,heading:String,details:=true) -> String:
 var ordered:=rows.duplicate();ordered.sort_custom(func(a:Dictionary,b:Dictionary):return float(a.amount)>float(b.amount))
 var lines:=PackedStringArray([heading]);var rest:=0.0
 for i in ordered.size():
  var source:Dictionary=ordered[i]
  if i>=12:rest+=float(source.amount);continue
  var line:="%s: %.2f" % [source.name,source.amount]
  if details:line+=" (base %.2f + bonus %.2f + %s %.2f; %.2f staffed levels)" % [source.base,source.deposit_bonus,source.building,source.building_output,source.staffed_levels]
  lines.append(line)
 if ordered.size()>12:lines.append("%d other provinces: %.2f" % [ordered.size()-12,rest])
 if ordered.is_empty():lines.append("No current sources.")
 return "\n".join(lines)
func refresh() -> void:
 for child in get_children():remove_child(child);child.queue_free()
 var data:=Native.invoke("army_supplies");var c:Dictionary=data.get("country",{});var s:Dictionary=data.get("supply",{})
 _label(self,"Army Resources",true).add_theme_font_size_override("font_size",23)
 var scroll:=ScrollContainer.new();scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_SHOW_NEVER;scroll.size_flags_vertical=SIZE_EXPAND_FILL;scroll.size_flags_horizontal=SIZE_EXPAND_FILL;add_child(scroll)
 var body:=VBoxContainer.new();body.size_flags_horizontal=SIZE_EXPAND_FILL;scroll.add_child(body)
 var grid:=_table(body,"Military supplies",["Resource","Stored","Monthly input","Last use"])
 for good:String in ["iron","saltpeter","horses"]:
  var key:String={"iron":"iron","saltpeter":"saltpeter","horses":"horse"}[good]
  var title:=good.capitalize();var rows:Array=s.get("sources",{}).get(good,[])
  _cell(grid,title,"Military supply")
  var stock_tip:String={"iron":"Stored Iron: replenished by Iron deposits and Mines; consumed by weapon workshops. Initial reserve: 20.","saltpeter":"Stored Saltpeter: replenished by Saltpeter deposits and Nitraries; consumed by firearms and artillery. Initial reserve: 10.","horses":"Stored Horses: replenished by Livestock provinces and Pastures. No current consumption. Initial reserve: 0."}[good]
  _cell(grid,"%.2f" % float(c.get("weapon_"+good,0)),stock_tip)
  _cell(grid,"+%.2f" % float(s.get(key+"_income",0)),_sources(rows,"Projected monthly "+title+" supply. Staffing and control apply."))
  var usage:=float(s.get(good+"_used",0))
  var use_tip:String="Weapon manufacture at the last monthly review." if good=="iron" else "Gunpowder ammunition at the last monthly review; demand %.2f." % s.get("saltpeter_demand",0) if good=="saltpeter" else "Horses are stockpiled; recruitment and consumption rules are unchanged."
  var use_known:bool=good=="horses" or s.has(good+"_used")
  _cell(grid,("%.2f" % usage) if use_known else "?",use_tip if use_known else "Available after the next monthly supply review.")
 var metrics:=_table(body,"Equipment readiness",["Soldiers","Coverage","Effectiveness","Ammunition"])
 _cell(metrics,"%.0f" % s.get("men",0),"Soldiers counted at the last monthly equipment review.")
 _cell(metrics,"%.2f%%" % (100*float(s.get("coverage",1))),"Weapons assigned / soldiers. Common equipment gives 90% quality, Service 100%, Fine 110%.")
 _cell(metrics,"%.2f%%" % (100*float(s.get("effectiveness",1))),"Coverage and the equipped quality mix determine equipment effectiveness; shortages reduce it.")
 _cell(metrics,"%.2f%%" % (100*float(c.get("weapon_ammo_ratio",1))),"Saltpeter supplied / gunpowder ammunition demanded at the last monthly review.")
 var weapons:=_table(body,"Weapon stockpile",["Quality","Total","Equipped","Free"])
 var stock:Array=c.get("weapon_stock",[0,0,0]);var mix:Array=s.get("quality_mix",[0,0,0])
 for i in 3:
  _cell(weapons,["Common","Service","Fine"][i],"Quality " + ["90%","100%","110%"][i])
  _cell(weapons,"%.2f" % float(stock[i]),"Stored weapons include equipment assigned to soldiers. Starting armies receive 85% Common and 15% Service; workshops add new weapons. Wear and casualties remove them.")
  _cell(weapons,"%.2f" % float(mix[i]),"Assigned at the last monthly review. Higher grades replace common weapons first.")
  _cell(weapons,"%.2f" % maxf(0,float(stock[i])-float(mix[i])),"Total minus equipment assigned at the last monthly review.")
 var workshops:=_table(body,"Production",["Smithies","Armory capacity","Gun workshops","Weapons made"])
 for kind:String in ["smithies","armories","gun_workshops"]:
  _cell(workshops,"%.0f" % s.get(kind,0),_sources(s.get("facility_sources",{}).get(kind,[]),"Controlled production sites. Master Armories count as two Armory levels; available workforce limits actual output.",false))
 _cell(workshops,"%.2f" % s.get("weapons_created",0),"Manufactured at last monthly review using %.2f Iron. Effective staffing, workshop capacity and weapon policy determine output, capped by available Iron." % s.get("iron_used",0))
 _label(body,"Production policy",true)
 var row:=HBoxContainer.new();body.add_child(row)
 for i in 3:
  var button:Button=app._button(row,["Common","Service","Fine"][i],func():await app._act("weapon_policy",{"quality":i});refresh());button.size_flags_horizontal=SIZE_EXPAND_FILL;button.toggle_mode=true;button.button_pressed=int(c.get("weapon_quality_target",1))==i
  button.tooltip_text=["Smithies; 0.02 Iron per weapon.","An Armory or gun workshop; 0.04 Iron per weapon.","Three Armory levels, two gun workshops, or Modernization 3; 0.06 Iron per weapon."][i]
