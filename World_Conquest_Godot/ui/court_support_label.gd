extends Label
## Plain text remains the accessible fallback; hover presents signed colours.
var sources: Dictionary={}
func update_sources(value: float, breakdown: Dictionary) -> void:
 sources=breakdown.duplicate()
 text="Monthly support  %+.2f" % value
 tooltip_text=text
 for cause: String in sources:
  var amount:=float(sources[cause])
  if absf(amount)>0.000000001:tooltip_text+="\n%s: %+.2f / month" % [cause,amount]
func _make_custom_tooltip(_text: String) -> Object:
 var panel:=PanelContainer.new()
 panel.name="SupportBreakdownTooltip"
 var trim:=StyleBoxFlat.new()
 trim.bg_color=Color("#17212b");trim.border_color=Color("#b4b1a8")
 trim.set_border_width_all(1);trim.set_content_margin_all(10)
 panel.add_theme_stylebox_override("panel",trim)
 var box:=VBoxContainer.new();box.custom_minimum_size.x=350;panel.add_child(box)
 var heading:=Label.new();heading.text=text;heading.add_theme_color_override("font_color",Color.WHITE);box.add_child(heading)
 for cause: String in sources:
  var amount:=float(sources[cause])
  if absf(amount)<=0.000000001:continue
  var line:=Label.new();line.text="%s: %+.2f / month" % [cause,amount]
  line.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
  line.add_theme_color_override("font_color",Color("#79d88b") if amount>0 else Color("#ef8888"))
  box.add_child(line)
 return preload("res://ui/tooltip_numbers.gd").panel(panel)
