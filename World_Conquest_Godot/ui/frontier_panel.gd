extends VBoxContainer
## Contextual terms and step-by-step progress. The simulation owns the
## quote, chosen supply point, payment and completion.
const Native = preload("res://ui/native_campaign.gd")
var host
var _target := ""
var _cancel := false
var _stamp := []
var _decline := false
var _terms: Label
var _result: Label
var _warning: Label
var _progress := ProgressBar.new()
var _sign := Button.new()
var _expeditions: Button
var _weather: Button
var _plots := PopupMenu.new()
var _open := false
var legacy_compacts := false

func _line(tone: String) -> Label:
	var label := Label.new()
	label.add_theme_color_override("font_color",Color(tone))
	label.add_theme_font_size_override("font_size",16)
	label.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	label.mouse_filter=Control.MOUSE_FILTER_IGNORE
	add_child(label)
	return label

func setup(app, details: Control) -> void:
	host=app
	name="FrontierTerms"
	details.add_child(self)
	hide()
	_warning=_line("#903918")
	_terms=_line("#362718")
	_progress.custom_minimum_size.y=12
	_progress.show_percentage=false
	add_child(_progress)
	_result=_line("#264d34")
	_sign.name="Commission"
	_sign.focus_mode=Control.FOCUS_NONE
	_sign.pressed.connect(_commit)
	add_child(_sign)

func add_actions(status: Control) -> void:
	_expeditions=host._button(status,"Expeditions",_menu)
	_expeditions.name="Expeditions"
	_expeditions.focus_mode=Control.FOCUS_NONE
	_expeditions.add_child(_plots)
	_plots.index_pressed.connect(func(i: int):
		var id: String=str(_plots.get_item_metadata(i))
		if id.begins_with("JPN-"): _go(id))
	_weather=host._button(status,"Typhoon",_track,false)
	_weather.name="StormWatch"
	_weather.focus_mode=Control.FOCUS_NONE
	_weather.add_theme_color_override("font_color", Color("#ffcd84"))
	_expeditions.hide()
	_weather.hide()

func reset(enabled: bool) -> void:
	_stamp.clear()
	_target=""
	_decline=false
	_open=enabled
	_expeditions.visible=enabled and legacy_compacts
	_weather.hide()
	_plots.hide()
	hide()

func update_reports(state: Dictionary) -> void:
	if not _open:return
	var jobs: Array=state.get("frontier_expeditions",[])
	var title := "Expeditions" if jobs.is_empty() else "Expeditions %d/2" % jobs.size()
	_expeditions.text=title
	var lines := PackedStringArray(["Find a neutral district or review a local compact."])
	for row: Dictionary in jobs:
		lines.append("%s   ·   %s" % [row.name, row.reason if row.paused else "%d months left" % row.remaining])
	_expeditions.tooltip_text="\n".join(lines)
	var wind: Dictionary=state.get("cyclone",{})
	var repairs: Dictionary=state.get("storm_repairs",{})
	_weather.visible=not wind.is_empty() or not repairs.is_empty()
	if not _weather.visible:return
	var info := PackedStringArray()
	if not wind.is_empty():
		_weather.text="Typhoon  %dd" % wind.days
		info.append("Track the eye near %s.\n%d districts hit so far, %d of yours." % [wind.coast,wind.affected,wind.owned])
	else:
		_weather.text="Repairs  %d" % repairs.count
		info.append("Go to the last district due to recover.")
	if not repairs.is_empty(): info.append("%d of your districts under repair. Up to %d days left." % [repairs.count,repairs.days])
	info.append("Floods reduce output and supply and slow marches. Select a district to see its losses.")
	_weather.tooltip_text="\n".join(info)

func _track() -> void:
	var wind: Dictionary=host.state.get("cyclone",{})
	if not wind.is_empty():
		host.world_map.focus_position(Vector2(wind.x,wind.y),clampf(175./float(wind.radius),.65,1.8))
	elif host.state.has("storm_repairs"):
		_go(host.state.storm_repairs.site)

func _go(id: String) -> void:
	host.world_map.focus_province(id,6.0)
	host._select_province(id)
	host._province_inspector._tabs.current_tab=0

func _menu() -> void:
	var view:=Native.invoke("settlement_quote")
	if not view.get("ok",false):
		host._message(view.get("message","No expedition reports."))
		return
	_plots.clear()
	_plots.add_separator("Expeditions   ·   %d/%d" % [view.active.size(),view.limit])
	for row: Dictionary in view.active:
		_plots.add_item("%s   ·   %s" % [row.name, "Paused" if row.paused else "%d months left" % row.remaining])
		_plots.set_item_metadata(_plots.item_count-1,row.province)
	_plots.add_separator("Nearby settlements")
	if view.get("sites",[]).is_empty():
		_plots.add_item("Select a neutral frontier district for terms.")
		_plots.set_item_disabled(_plots.item_count-1,true)
	for row: Dictionary in view.get("sites",[]):
		_plots.add_item("%s   ·   %s   ·   %.2f gold" % [row.name,row.via.capitalize(),row.cost])
		_plots.set_item_metadata(_plots.item_count-1,row.province)
		_plots.set_item_tooltip(_plots.item_count-1,"%s   ·   %d months   ·   %.2f gold each month" % [row.source_name,row.months,row.monthly] if row.available else row.reason)
	_plots.reset_size()
	var dims := _plots.size
	var pos := _expeditions.global_position
	if not get_viewport().gui_embed_subwindows: pos += Vector2(get_window().position)
	_plots.popup(Rect2i(Vector2i(pos.x,maxf(0,pos.y-dims.y-8)),dims))

func refresh(province: Dictionary) -> void:
	if not _open or not legacy_compacts:
		hide()
		return
	var district:=str(province.get("id",""))
	var is_site: bool=province.get("region_pack","") in ["frontier","southern"] and province.get("owner","")=="Neutral"
	var loss:=int(province.get("storm_damage",0))
	visible=is_site or loss>0
	_warning.visible=loss>0
	if loss>0:
		_warning.text="Flood repairs   ·   %d days left\nOutput −%d%%   ·   Supply −%.1f%%   ·   March +%.1f%%" % [province.get("storm_days",0),loss,.6*loss,.5*loss]
	_terms.visible=is_site
	_sign.visible=is_site
	_result.visible=is_site
	if not is_site:
		_progress.hide()
		_target=""
		_stamp.clear()
		return
	var current: Dictionary=host.state
	var signature := [district,current.date.month,int(current.day/7.),current.countries[current.player_tag].treasury,current.get("frontier_expeditions",[]),province.get("controller","")]
	if signature==_stamp:return
	_stamp=signature
	var answer:=Native.invoke("settlement_quote",{"province":district})
	if not answer.get("ok",false):
		_terms.text=answer.get("message","No expedition terms available.")
		_result.hide()
		_progress.hide()
		_sign.hide()
		_stamp.clear()
		return
	var row: Dictionary=answer.quote
	_decline=false
	_target=district
	_cancel=row.active
	var usable: bool=row.available or row.active
	_progress.visible=row.active
	_sign.disabled=not usable
	_sign.visible=not row.source.is_empty()
	_result.add_theme_color_override("font_color",Color("#89381e") if not row.reason.is_empty() else Color("#27542e"))
	_sign.tooltip_text="Withdraw the expedition. Paid expenses and growth stay in place." if row.active else "Supply a permanent settlement. The existing community keeps its population, faith and culture. Establish a core separately."
	if row.active:
		_terms.text="%s   ·   %s from %s\n%d of %d months   ·   %.2f gold/month   ·   +%d residents" % ["Paused" if row.paused else "Expedition",row.via.capitalize(),row.source_name,row.progress,row.months,row.monthly,row.growth]
		_progress.max_value=row.months
		_progress.value=row.progress
		_sign.text="Withdraw expedition"
		_result.text=row.reason if row.paused else "Local compact in %d paid months." % row.remaining
	else:
		_terms.text="Local compact   ·   %d residents" % row.population
		if not row.source.is_empty():
			_terms.text+="\n%s via %s   ·   %d months\n%.2f gold/month   ·   +%d residents/month" % [row.via.capitalize(),row.source_name,row.months,row.monthly,row.growth]
		_sign.text="Colonize   ·   %.2f gold upfront" % row.cost
		_result.text=row.reason if not row.available else "Total %.2f gold. A core requires a separate project." % (row.cost+row.months*row.monthly)
		if not usable:_sign.tooltip_text=row.reason

func _commit() -> void:
	if _target.is_empty() or _target!=host.selected_province:return
	if _cancel and not _decline:
		_decline=true
		_sign.text="Confirm withdrawal"
		return
	_sign.disabled=true
	_stamp.clear()
	await host._act("settlement_cancel" if _cancel else "settlement_start",{"province":_target})
	if not host.selected_province.is_empty(): host._render_inspection(host.selected_province)
