extends PanelContainer
## Read-only modifier group. Retain the frame/header while the icon signature is unchanged.
const Native=preload("res://ui/native_campaign.gd")
static var textures: Dictionary={}
var app: Control
var scope: String
var entity: String
var last_day:=-1
var queued:=false
var icons: HFlowContainer
var heading: Label
func _caption(label: Label) -> void:
 label.add_theme_color_override("font_color", Color("#f0d195") if scope=="country" else Color("#392f20"))
 label.add_theme_color_override("font_shadow_color", Color.TRANSPARENT)
 label.add_theme_constant_override("outline_size",0)
 label.add_theme_font_size_override("font_size",16)
func configure(host: Control, kind: String, id: String) -> void:
 app=host;scope=kind;entity=id;name="ActiveModifiers"
 if icons==null:
  var border:=StyleBoxFlat.new();border.bg_color=Color("#eee0c5");border.border_color=Color("#b7a785");border.set_border_width_all(1);border.set_content_margin_all(9);add_theme_stylebox_override("panel",border)
  if scope=="country":
   border.bg_color=Color("#142228");border.border_color=Color("#6a614b");border.set_corner_radius_all(3)
  var content:=VBoxContainer.new();add_child(content)
  heading=Label.new();heading.text="Modifiers";_caption(heading);content.add_child(heading)
  content.add_child(HSeparator.new());icons=HFlowContainer.new();icons.name="ModifierIcons";content.add_child(icons)
 refresh()
func _process(_delta: float) -> void:
 if is_visible_in_tree() and not queued and int(app.state.get("day",0))!=last_day:
  queued=true;app._after_day(self,refresh)
static func texture(icon: String) -> Texture2D:
 if textures.has(icon):return textures[icon]
 var path: String="res://Assets/ui/modifiers/"+icon+".png"
 if not FileAccess.file_exists(path):path="res://Assets/ui/modifiers/modifier.png"
 var image:=Image.load_from_file(ProjectSettings.globalize_path(path))
 if image==null or image.is_empty():return null
 image.generate_mipmaps()
 textures[icon]=ImageTexture.create_from_image(image);return textures[icon]
func refresh() -> void:
 queued=false;last_day=int(app.state.get("day",0))
 if entity.is_empty():return
 var result:=Native.invoke("modifiers",{"scope":scope,"id":entity})
 var stamp:=JSON.stringify(result.get("modifiers",[]))
 if get_meta("stamp","")==stamp:
  for child in icons.get_children():
   if child is Button and child.has_meta("modifier"):child.tooltip_text=_tooltip(child.get_meta("modifier"))
  return
 set_meta("stamp",stamp)
 if scope=="country":heading.text="National modifiers    ·    %d active" % result.get("modifiers",[]).size()
 for child in icons.get_children():icons.remove_child(child);child.queue_free()
 for modifier: Dictionary in result.get("modifiers",[]):
  var button:=Button.new();button.name="Modifier_"+str(modifier.id).validate_node_name();button.icon=texture(str(modifier.get("icon","modifier")));button.expand_icon=true
  button.custom_minimum_size=Vector2(36,36);button.add_theme_constant_override("icon_max_width",28)
  var notes:=PackedStringArray([str(modifier.get("name",modifier.id)).replace("_"," ").capitalize()])
  if scope=="country":
   button.text=notes[0];button.add_theme_font_size_override("font_size",14)
   button.expand_icon=false;button.add_theme_constant_override("icon_max_width",22)
   button.custom_minimum_size.x=96
  button.set_meta("modifier",modifier.duplicate(true))
  button.tooltip_text=_tooltip(modifier);icons.add_child(button)
 if icons.get_child_count()==0:
  var empty:=Label.new();_caption(empty);empty.text="No active modifiers";empty.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART;empty.custom_minimum_size.x=150;icons.add_child(empty)

func _tooltip(modifier: Dictionary) -> String:
 var notes:=PackedStringArray([str(modifier.get("name",modifier.get("id","Modifier"))).replace("_"," ").capitalize()])
 for key: String in modifier:
  if key in ["expires_day","until_day","end_day"] and modifier[key]!=null:notes.append("Expires: "+preload("res://ui/campaign_date.gd").expires(int(modifier[key]),app.state))
  elif key=="expires_month" and modifier[key]!=null:notes.append("Expires: "+preload("res://ui/campaign_date.gd").month_deadline(int(modifier[key]),app.state))
  elif key not in ["id","name","icon"]:notes.append(key.replace("_"," ").capitalize()+": "+str(modifier[key]))
 return "\n".join(notes)
