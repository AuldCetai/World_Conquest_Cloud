extends VBoxContainer
signal refreshed(data: Dictionary)
const Native=preload("res://ui/native_campaign.gd")
const Style=preload("res://ui/mandate_style.gd")
var _score: Label
var _gain: Label
var _meter: ProgressBar
var _remaining: Label
var _last_day: int=-1
var _host: Control
func configure(app: Control, mandate: Dictionary, dialog: AcceptDialog, _show_painting: bool = true) -> void:
	name="MandateReforms"
	_host=app
	_last_day=int(app.state.get("day",0))
	add_theme_constant_override("separation",3)
	var heading:=HBoxContainer.new()
	add_child(heading)
	var words:=VBoxContainer.new()
	words.size_flags_horizontal=Control.SIZE_EXPAND_FILL
	heading.add_child(words)
	app._label(words,"Mandate").add_theme_font_size_override("font_size",27)
	_score=app._label(words)
	_score.name="MandateScore"
	_score.add_theme_font_size_override("font_size",31)
	_score.mouse_filter=Control.MOUSE_FILTER_STOP
	_score.mouse_entered.connect(_request_refresh)
	_gain=app._label(heading)
	_gain.name="MonthlyMandateGain"
	_gain.add_theme_font_size_override("font_size",18)
	_gain.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
	_meter=ProgressBar.new()
	_meter.name="MandateProgress"
	_meter.max_value=100
	_meter.step=.01
	_meter.show_percentage=false
	_meter.custom_minimum_size.y=22
	_meter.add_theme_stylebox_override("background",Style.plate(Color("#25312b"),Style.GOLD))
	_meter.add_theme_stylebox_override("fill",Style.plate(Color("#cf9b32"),Color("#f1cb62")))
	add_child(_meter)
	var marker:=Control.new()
	marker.name="ReformThreshold75"
	marker.mouse_filter=Control.MOUSE_FILTER_IGNORE
	marker.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	_meter.add_child(marker)
	marker.draw.connect(func():
		var x:=marker.size.x*.75
		marker.draw_line(Vector2(x,0),Vector2(x,marker.size.y),Color("#fff0c0"),2.)
		marker.draw_colored_polygon(PackedVector2Array([Vector2(x-5,0),Vector2(x+5,0),Vector2(x,6)]),Style.GOLD))
	marker.resized.connect(marker.queue_redraw)
	_remaining=app._label(self)
	_remaining.name="MandateRemaining"
	_remaining.add_theme_font_size_override("font_size",18)
	var cost: Label=app._label(self,"All reforms require 75 Mandate.")
	cost.name="MandateReformCost"
	cost.add_theme_font_size_override("font_size",17)
	_update_score(mandate)
	var title:=HBoxContainer.new()
	add_child(title)
	app._label(title,"Imperial Reforms").size_flags_horizontal=Control.SIZE_EXPAND_FILL
	app._label(title,"%d / 7" % int(mandate.get("reforms",0)))
	var icons: Array[String]=["administration","subjects","commerce","conscription","faith","commerce","administration"]
	for index in mandate.get("reform_options",[]).size():
		var tier: int=index+1
		var spec: Dictionary=mandate.reform_options[index]
		var enacted: bool=int(mandate.get("reforms",0))>=tier
		var next: bool=tier==int(mandate.get("reforms",0))+1
		var button: Button=app._button(self,"",func():button_action(app,dialog,tier))
		button.name="MandateReform%d" % tier
		button.custom_minimum_size.y=50
		button.disabled=not mandate.get("can_reform",false) or not next
		button.add_theme_stylebox_override("disabled",Style.plate(Color("#203b2e") if enacted else Color("#132823"),Color("#89b36c") if enacted else Color("#6e7355")))
		if next:button.add_theme_stylebox_override("normal",Style.plate(Color("#293c2b"),Color("#f1ce68"),2))
		var line:=HBoxContainer.new()
		line.mouse_behavior_recursive=Control.MOUSE_BEHAVIOR_DISABLED
		line.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
		line.offset_left=8;line.offset_right=-8;line.offset_top=5;line.offset_bottom=-5
		button.add_child(line)
		var state: Label=app._label(line,"✓" if enacted else "◇")
		state.name="ReformState"
		state.custom_minimum_size.x=23
		state.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
		state.add_theme_color_override("font_color",Color("#a1ce88") if enacted else Style.GOLD)
		var icon:=TextureRect.new()
		icon.texture=app._texture("res://Assets/ui/laws/%s.png" % icons[index%icons.size()])
		icon.custom_minimum_size=Vector2(40,40)
		icon.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
		icon.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_CENTERED
		line.add_child(icon)
		var copy:=VBoxContainer.new()
		copy.size_flags_horizontal=Control.SIZE_EXPAND_FILL
		copy.add_theme_constant_override("separation",0)
		line.add_child(copy)
		var label: Label=app._label(copy,str(spec.name))
		label.add_theme_font_size_override("font_size",18)
		label.clip_text=true
		var effects:=preload("res://ui/value_requirements.gd").effects(spec)
		var short_effect: Label=app._label(copy,effects.split("\n")[2] if effects.split("\n").size()>2 else "")
		short_effect.add_theme_font_size_override("font_size",15)
		short_effect.add_theme_color_override("font_color",Color("#c7c97e"))
		short_effect.clip_text=true
		if not enacted:
			var lock: Label=app._label(line,"◆" if next else "🔒")
			lock.vertical_alignment=VERTICAL_ALIGNMENT_CENTER
			lock.add_theme_color_override("font_color",Style.GOLD if next else Style.MUTED)
		button.tooltip_text=("Completed. Effects are active." if enacted else "Requires previous reform, 75 Mandate and the imperial title.")+effects
		if tier==7:button.tooltip_text+="\nUnified registers reduce Liberty Desire by 6 points in each imperial district. Local treasuries and armies remain separate."
		if index<mandate.get("reform_options",[]).size()-1:
			var link:=ColorRect.new()
			link.name="ReformConnection%d" % (tier+1)
			link.color=Color("#89b36c") if enacted else Style.GOLD
			link.custom_minimum_size=Vector2(2,3)
			link.size_flags_horizontal=Control.SIZE_SHRINK_CENTER
			link.mouse_filter=Control.MOUSE_FILTER_IGNORE
			add_child(link)
func button_action(app: Control, dialog: AcceptDialog, tier: int) -> void:
	await app._act("mandate_reform",{"tier":tier})
	dialog.queue_free()
	app._open_mandate.call_deferred()

func _update_score(mandate: Dictionary) -> void:
	_score.text="%.2f / 100" % float(mandate.get("mandate",0))
	_meter.value=float(mandate.get("mandate",0))
	var change:=float(mandate.get("monthly_gain",0))
	_gain.text="%s %+.2f / month" % ["▲" if change>0 else "▼" if change<0 else "•",change]
	_gain.add_theme_color_override("font_color",Color("#a8cd65") if change>=0 else Color("#f08c7e"))
	var needed:=maxf(0,75.-_meter.value)
	_remaining.text="Ready for the next reform" if needed==0 else "%.2f more needed%s" % [needed,"     ≈ %d months" % ceili(needed/change) if change>0 else ""]
	var gain:=float(mandate.get("monthly_gain",0))
	var direction: String="grows" if gain>0 else "shrinks" if gain<0 else "is unchanged"
	_score.tooltip_text="Mandate %s by %+.2f per month at current conditions." % [direction,gain]
	for key: String in mandate.get("breakdown",{}):
		_score.tooltip_text+="\n%s: %+.2f / month" % [key,mandate.breakdown[key]]
	_score.tooltip_text+="\nLegitimacy below 75: -0.25/month; 75+: +0.25 plus 0.01 per point above 75.\nAverage Authority below 60: no gain; 60+: (Authority - 50) x 0.01/month.\nExternal tributaries at 50+ opinion add 0.05 per month and 0.10 once per new province.\nInternal districts add 0.035 at up to 35% Liberty Desire or 0.015 up to 50%. Withholding or occupied districts cost 0.035."
	_score.tooltip_text+="\nGreat Wall key provinces outside imperial or subject control: %d (-0.05 each)." % int(mandate.get("unheld_wall_keys",0))
	_score.tooltip_text+="\nPositive entries increase Mandate; negative entries reduce it. Total is limited to 0-100.\nTributary growth is counted once at the next monthly settlement."
	var effects: Dictionary=mandate.get("effects",{})
	_score.tooltip_text+="\nCurrent effects: unrest %+.2f; hired army cost %+.1f%%; recruitment cost %+.1f%%; yearly prestige %+.2f." % [effects.get("unrest",0),effects.get("mercenary_cost_pct",0),effects.get("recruitment_cost_pct",0),effects.get("yearly_prestige",0)]
	_gain.tooltip_text=_score.tooltip_text
	_meter.tooltip_text=_score.tooltip_text
func _request_refresh() -> void:
	_host._after_day(self,_refresh_score)
func _refresh_score() -> void:
	var data: Dictionary=Native.invoke("mandate_status").get("mandate",{})
	if not data.is_empty():
		_update_score(data)
		refreshed.emit(data)
		for tier: int in range(1,8):
			var button:=get_node_or_null("MandateReform%d" % tier) as Button
			if button!=null:button.disabled=not data.get("can_reform",false) or tier!=int(data.get("reforms",0))+1
func _process(_delta: float) -> void:
	if not is_instance_valid(_host) or not get_parent().is_visible_in_tree():return
	var day:=int(_host.state.get("day",0))
	if day==_last_day:return
	_last_day=day
	_host._after_day(self,_refresh_score)
