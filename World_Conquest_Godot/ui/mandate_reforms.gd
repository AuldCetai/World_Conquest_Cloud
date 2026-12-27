extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
var _score: Label
var _last_day: int=-1
var _host: Control
func configure(app: Control, mandate: Dictionary, dialog: AcceptDialog, show_painting: bool = true) -> void:
	name="MandateReforms"
	var painting:=TextureRect.new()
	painting.texture=app._texture("res://Assets/backgrounds/mandate_of_heaven_v268.png")
	painting.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	painting.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	painting.custom_minimum_size=Vector2(0,170)
	add_child(painting)
	painting.visible = show_painting
	_host=app
	_last_day=int(app.state.get("day",0))
	_score=app._label(self)
	_score.name="MandateScore"
	_score.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	_score.mouse_filter=Control.MOUSE_FILTER_STOP
	_score.add_theme_color_override("font_color", Color.WHITE)
	_score.mouse_entered.connect(_request_refresh)
	_update_score(mandate)
	var cost: Label = app._label(self,"All reforms require 75 Mandate.")
	cost.name = "MandateReformCost"
	cost.add_theme_color_override("font_color", Color.WHITE)
	for index in mandate.get("reform_options",[]).size():
		var tier: int=index+1
		var spec: Dictionary=mandate.reform_options[index]
		var enacted: bool=int(mandate.get("reforms",0))>=tier
		if index>0:
			var link: Label=app._label(self,"\u2502")
			link.name="ReformConnection%d" % tier
			link.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
			link.add_theme_color_override("font_color",Color("#8fd5a0") if enacted else Color("#c8af79"))
		var button: Button=app._button(self,"%s%s" % ["\u2713  " if enacted else "\u25c7  ",spec.name],func():
			button_action(app,dialog,tier))
		button.clip_text=true
		button.add_theme_color_override("font_disabled_color",Color("#c4c6bc"))
		if enacted:
			button.add_theme_color_override("font_disabled_color",Color("#a4e7af"))
			var complete:=StyleBoxFlat.new()
			complete.bg_color=Color("#2b4538")
			complete.border_color=Color("#8fc79c")
			complete.set_border_width_all(2)
			complete.set_content_margin_all(7)
			button.add_theme_stylebox_override("disabled",complete)
		button.name="MandateReform%d" % tier
		button.disabled=not mandate.get("can_reform",false) or tier!=int(mandate.get("reforms",0))+1
		button.tooltip_text=("Completed. Effects are active." if enacted else "Requires previous reform, 75 Mandate and the imperial title.")+preload("res://ui/value_requirements.gd").effects(spec)
		if tier==7:button.tooltip_text+="\nPeacefully incorporates Chinese subjects and their armies; existing province IDs remain unchanged."
func button_action(app: Control, dialog: AcceptDialog, tier: int) -> void:
	await app._act("mandate_reform",{"tier":tier})
	dialog.queue_free()
	app._open_mandate.call_deferred()

func _update_score(mandate: Dictionary) -> void:
	_score.text="Mandate %.2f / 100     \u00b7     Monthly change %+.2f" % [mandate.get("mandate",0),mandate.get("monthly_gain",0)]
	var gain:=float(mandate.get("monthly_gain",0))
	var direction: String="grows" if gain>0 else "shrinks" if gain<0 else "is unchanged"
	_score.tooltip_text="Mandate %s by %+.2f per month at current conditions." % [direction,gain]
	for key: String in mandate.get("breakdown",{}):
		_score.tooltip_text+="\n%s: %+.2f / month" % [key,mandate.breakdown[key]]
	_score.tooltip_text+="\nLegitimacy below 75: -0.25/month; 75+: +0.25 plus 0.01 per point above 75.\nAverage Authority below 60: no gain; 60+: (Authority - 50) x 0.01/month.\nEach tributary with opinion 50+: +0.05/month; each new tributary province: +0.10 once."
	_score.tooltip_text+="\nGreat Wall key provinces outside imperial or subject control: %d (-0.05 each)." % int(mandate.get("unheld_wall_keys",0))
	_score.tooltip_text+="\nPositive entries increase Mandate; negative entries reduce it. Total is limited to 0-100.\nTributary growth is counted once at the next monthly settlement."
	var effects: Dictionary=mandate.get("effects",{})
	_score.tooltip_text+="\nCurrent effects: unrest %+.2f; hired army cost %+.1f%%; recruitment cost %+.1f%%; yearly prestige %+.2f." % [effects.get("unrest",0),effects.get("mercenary_cost_pct",0),effects.get("recruitment_cost_pct",0),effects.get("yearly_prestige",0)]
func _request_refresh() -> void:
	_host._after_day(self,_refresh_score)
func _refresh_score() -> void:
	var data: Dictionary=Native.invoke("mandate_status").get("mandate",{})
	if not data.is_empty():_update_score(data)
func _process(_delta: float) -> void:
	if not is_instance_valid(_host) or not is_visible_in_tree():return
	var day:=int(_host.state.get("day",0))
	if day==_last_day:return
	_last_day=day
	_host._after_day(self,_refresh_score)
