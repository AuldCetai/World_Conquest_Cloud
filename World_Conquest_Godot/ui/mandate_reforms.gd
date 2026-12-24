extends VBoxContainer
func configure(app: Control, mandate: Dictionary, dialog: AcceptDialog, show_painting: bool = true) -> void:
	name="MandateReforms"
	var painting:=TextureRect.new()
	painting.texture=app._texture("res://Assets/backgrounds/mandate_of_heaven_v268.png")
	painting.expand_mode=TextureRect.EXPAND_IGNORE_SIZE
	painting.stretch_mode=TextureRect.STRETCH_KEEP_ASPECT_COVERED
	painting.custom_minimum_size=Vector2(0,170)
	add_child(painting)
	painting.visible = show_painting
	var score: Label=app._label(self,"Mandate %.2f / 100     ·     Monthly change %+.2f" % [mandate.get("mandate",0),mandate.get("monthly_gain",0)])
	score.autowrap_mode=TextServer.AUTOWRAP_WORD_SMART
	score.add_theme_color_override("font_color", Color.WHITE)
	score.tooltip_text="75 Mandate purchases the next reform.\nLegitimacy 75+, high effective Authority, loyal tributaries and growing tributaries sustain the Mandate."
	for key: String in mandate.get("breakdown",{}):score.tooltip_text+="\n%s: %+.2f" % [key,mandate.breakdown[key]]
	var effects: Dictionary = mandate.get("effects", {})
	score.tooltip_text += "\nCurrent effects: unrest %+.2f; hired army cost %+.1f%%; recruitment cost %+.1f%%; yearly prestige %+.2f." % [effects.get("unrest",0),effects.get("mercenary_cost_pct",0),effects.get("recruitment_cost_pct",0),effects.get("yearly_prestige",0)]
	var cost: Label = app._label(self,"All reforms require 75 Mandate.")
	cost.name = "MandateReformCost"
	cost.add_theme_color_override("font_color", Color.WHITE)
	for index in mandate.get("reform_options",[]).size():
		var tier: int=index+1
		var spec: Dictionary=mandate.reform_options[index]
		var enacted: bool=int(mandate.get("reforms",0))>=tier
		var button: Button=app._button(self,"%d. %s%s" % [tier,spec.name," (enacted)" if enacted else ""],func():
			button_action(app,dialog,tier))
		button.clip_text=true
		button.name="MandateReform%d" % tier
		button.disabled=not mandate.get("can_reform",false) or tier!=int(mandate.get("reforms",0))+1
		button.tooltip_text="Requires previous reform, 75 Mandate and the imperial title."+preload("res://ui/value_requirements.gd").effects(spec)
		if tier==7:button.tooltip_text+="\nPeacefully incorporates Chinese subjects and their armies; existing province IDs remain unchanged."
func button_action(app: Control, dialog: AcceptDialog, tier: int) -> void:
	await app._act("mandate_reform",{"tier":tier})
	dialog.queue_free()
	app._open_mandate.call_deferred()
