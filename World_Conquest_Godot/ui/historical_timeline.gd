extends RefCounted
const Native=preload("res://ui/native_campaign.gd")
const Ink=preload("res://ui/economy_style.gd")
static func open(host: Control) -> void:
 var dialog:=AcceptDialog.new()
 dialog.name="HistoricalTimelineWindow"
 dialog.title="Timeline"
 dialog.wrap_controls=false
 host.add_child(dialog)
 host._theme_dialog(dialog)
 dialog.get_ok_button().text="Close"
 var page:=VBoxContainer.new()
 dialog.add_child(page)
 var data:=Native.invoke("historical_timeline")
 if data.get("events",[]).is_empty():
  var book:=Native.read_json("res://data/events/japan_timeline.json")
  data={"events":book.get("events",[]),"date":"1400-01-01","historical_enabled":host.campaign_options.world_events=="historical","eligible":false}
 if host.state.is_empty():
  for entry: Dictionary in data.events:
   for pair: Array in [["{edo_place}","the eastern settlement"],["{himeji_place}","the western fortress"],["{european}","Overseas Merchants"]]:entry.title=str(entry.title).replace(pair[0],pair[1])
   entry.description="Participants will use current in-game nation and character names when this event occurs."
 var heading:=Ink.label("Japan Chronicle",26,Ink.GOLD,true)
 page.add_child(heading)
 var status:=Ink.label("Current date: "+str(data.date),17,Color.WHITE)
 status.name="TimelineCurrentDate"
 page.add_child(status)
 var note:=Ink.label("Historical sequence is active for nations whose capital is in Japan." if data.get("historical_enabled",false) else "Random World Events selected: the historical sequence is inactive. The final date remains24 March1603.",16)
 note.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
 page.add_child(note)
 var scroll:=ScrollContainer.new()
 scroll.name="TimelineScroll"
 scroll.horizontal_scroll_mode=ScrollContainer.SCROLL_MODE_DISABLED
 scroll.size_flags_vertical=Control.SIZE_EXPAND_FILL
 page.add_child(scroll)
 var line:=VBoxContainer.new()
 line.size_flags_horizontal=Control.SIZE_EXPAND_FILL
 line.add_theme_constant_override("separation",7)
 scroll.add_child(line)
 var marked:=false
 for entry: Dictionary in data.events:
  if not marked and str(entry.date)>=str(data.date):
   _marker(line,str(data.date));marked=true
  var panel:=PanelContainer.new()
  panel.name=str(entry.id)
  panel.add_theme_stylebox_override("panel",preload("res://ui/imperial_controls.gd").plate("#132722","#8c754a",1,8))
  line.add_child(panel)
  var row:=HBoxContainer.new();panel.add_child(row)
  var date:=Ink.label(str(entry.date).left(4) if entry.get("date_precision","")=="year" else str(entry.date),17,Ink.GOLD,true)
  date.custom_minimum_size.x=105
  row.add_child(date)
  var copy:=VBoxContainer.new();copy.size_flags_horizontal=Control.SIZE_EXPAND_FILL;row.add_child(copy)
  var title:=Ink.label(str(entry.title),18,Color.WHITE,true)
  title.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
  copy.add_child(title)
  var state:=str(entry.get("status","future")).replace("_"," ").capitalize()
  var small:=Ink.label(str(entry.get("kind","event")).capitalize()+" | "+state,14)
  copy.add_child(small)
  var tooltip:=str(entry.get("description",""))
  if entry.has("condition_text"):tooltip+="\nRequires: "+str(entry.condition_text)
  if not str(entry.get("reason","")).is_empty():tooltip+="\n"+str(entry.reason)
  if entry.has("past_date"):tooltip+="\nWindow closes: "+str(entry.past_date)
  if entry.has("history_note"):tooltip+="\n"+str(entry.history_note)
  title.tooltip_text=tooltip
  small.tooltip_text=tooltip
 if not marked:_marker(line,str(data.date))
 var viewport:=host.get_window().get_visible_rect().size
 dialog.min_size=Vector2i(minf(880,viewport.x-50),minf(740,viewport.y-70))
 dialog.size=dialog.min_size
 dialog.popup_centered(dialog.size)
 dialog.confirmed.connect(dialog.queue_free)
 dialog.canceled.connect(dialog.queue_free)
static func _marker(parent: Container,date: String) -> void:
 var marker:=Label.new()
 marker.name="CurrentDateMarker"
 marker.text=">  "+date+"  -  Current date"
 marker.add_theme_color_override("font_color",Color("#ffe08a"))
 marker.add_theme_font_size_override("font_size",19)
 marker.add_theme_stylebox_override("normal",preload("res://ui/imperial_controls.gd").plate("#304c42","#e5c773",1,9))
 parent.add_child(marker)
