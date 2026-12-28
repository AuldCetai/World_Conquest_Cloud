extends VBoxContainer

signal refreshed(mandate: Dictionary)
const Native = preload("res://ui/native_campaign.gd")
const GOLD := Color("#efcb85")
const JADE := Color("#aceaaf")
var _score: Label
var _cost: Label
var _bar: ProgressBar
var _host: Control
var _last_snapshot: Variant
var _last_reform_state: Array = []
var _buttons: Array[Button] = []

func configure(app: Control, mandate: Dictionary, dialog: AcceptDialog, show_painting: bool = true) -> void:
	name = "MandateReforms"
	add_theme_constant_override("separation", 4)
	_host = app
	_last_snapshot = app.state.get("mandate")
	if show_painting:
		var painting := TextureRect.new()
		painting.texture = app._texture("res://Assets/backgrounds/mandate_of_heaven_v268.png")
		painting.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
		painting.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_COVERED
		painting.custom_minimum_size = Vector2(0,170)
		add_child(painting)
	_score = app._label(self)
	_score.name = "MandateScore"
	_score.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_score.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_score.mouse_filter = Control.MOUSE_FILTER_STOP
	_score.add_theme_color_override("font_color", Color.WHITE)
	_score.add_theme_font_size_override("font_size", 20)
	_score.mouse_entered.connect(_request_refresh)
	_bar = ProgressBar.new()
	_bar.name = "MandateProgress"
	_bar.show_percentage = false
	_bar.step = .01
	_bar.custom_minimum_size.y = 10
	_bar.add_theme_stylebox_override("background", app._style("#060f14", "#8c754b", 0))
	_bar.add_theme_stylebox_override("fill", app._style("#d8a552", "#f7d999", 0))
	_bar.tooltip_text = "The marker shows the 75 Mandate needed for one reform."
	add_child(_bar)
	var mark := ColorRect.new()
	mark.color = Color("#ffffea")
	mark.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_bar.add_child(mark)
	mark.anchor_left = .75
	mark.anchor_right = .75
	mark.anchor_bottom = 1.
	mark.offset_left = -1
	mark.offset_right = 1
	mark.offset_top = -2
	mark.offset_bottom = 2
	_cost = app._label(self)
	_cost.name = "MandateReformCost"
	_cost.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_cost.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_cost.add_theme_font_size_override("font_size", 16)
	_cost.add_theme_color_override("font_color", GOLD)
	for index in mandate.get("reform_options", []).size():
		var tier: int = index + 1
		if tier > 1:
			var link: Label = app._label(self, "│")
			link.name = "ReformConnection%d" % tier
			link.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
			link.add_theme_font_size_override("font_size", 14)
		var button: Button = app._button(self, "", button_action.bind(app, dialog, tier))
		button.clip_text = true
		button.custom_minimum_size.y = 40
		button.name = "MandateReform%d" % tier
		_buttons.append(button)
	_update_score(mandate)

func _sync_reforms(mandate: Dictionary) -> void:
	var count := int(mandate.get("reforms", 0))
	var allowed := bool(mandate.get("can_reform", false))
	var emperor: bool = _host.state.player_tag == mandate.holder
	var status := [count, allowed, emperor]
	if status == _last_reform_state: return
	_last_reform_state = status
	_cost.text = "%d of %d enacted     ·     75 Mandate per reform" % [count, _buttons.size()]
	_cost.text += "     ·     Ready" if allowed else ("" if emperor else "     ·     Emperor only")
	for index in _buttons.size():
		var tier := index + 1
		var spec: Dictionary = mandate.reform_options[index]
		var enacted := count >= tier
		var upcoming := tier == count + 1
		var button := _buttons[index]
		button.disabled = not (allowed and upcoming)
		button.text = ("✓  " if enacted else "◇  ") + str(spec.name)
		if tier > 1:
			get_node("ReformConnection%d" % tier).add_theme_color_override("font_color", JADE if enacted else GOLD)
		button.add_theme_color_override("font_disabled_color", JADE if enacted else (GOLD if upcoming else Color("#c4cbc7")))
		var style: StyleBoxFlat = _host._style("#13252c", "#465553", 6)
		if enacted: style = _host._style("#183d34", "#83bb8a", 6)
		elif upcoming: style = _host._style("#302b22", "#c5a263", 6)
		style.set_corner_radius_all(3)
		button.add_theme_stylebox_override("disabled", style)
		var ready: StyleBoxFlat = _host._style("#21554e", "#f6ca7d", 6)
		ready.set_corner_radius_all(3)
		ready.set_border_width_all(2)
		button.add_theme_stylebox_override("normal", ready)
		button.add_theme_color_override("font_color", Color("#fff1c8"))
		var hint := "Enact for 75 Mandate."
		if enacted: hint = "Completed. Effects are active."
		elif not emperor: hint = "Only the Emperor may enact reforms."
		elif not upcoming: hint = "Enact %s first." % mandate.reform_options[index - 1].name
		elif not allowed: hint = "Requires 75 Mandate."
		button.tooltip_text = str(spec.name) + "\n" + hint if not enacted else hint
		button.tooltip_text += preload("res://ui/value_requirements.gd").effects(spec)
		if tier == 7: button.tooltip_text += "\nPeacefully incorporates Chinese subjects and their armies."

func button_action(app: Control, dialog: AcceptDialog, tier: int) -> void:
	await app._act("mandate_reform", {"tier":tier})
	if is_instance_valid(dialog) and not dialog.is_queued_for_deletion(): _request_refresh()

func _update_score(mandate: Dictionary) -> void:
	_sync_reforms(mandate)
	_bar.value = float(mandate.get("mandate", 0))
	_score.text = "Mandate %.2f / 100     ·     Monthly change %+.2f" % [_bar.value, mandate.get("monthly_gain",0)]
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
	_host._after_day(self, _refresh_score)

func _refresh_score() -> void:
	_last_snapshot = _host.state.get("mandate")
	var result: Dictionary = Native.invoke("mandate_status")
	if not result.get("ok", false): return
	var data: Dictionary = result.get("mandate", {})
	if not data.is_empty(): _update_score(data)
	refreshed.emit(data)

func _process(_delta: float) -> void:
	if not is_instance_valid(_host) or not is_visible_in_tree(): return
	# Snapshots are replaced even for commands that do not advance the day.
	var snapshot: Variant = _host.state.get("mandate")
	if is_same(snapshot, _last_snapshot): return
	_last_snapshot = snapshot
	_request_refresh()
