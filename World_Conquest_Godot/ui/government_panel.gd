extends VBoxContainer
const Native=preload("res://ui/native_campaign.gd")
const Gate=preload("res://ui/value_requirements.gd")
func configure(app: Control) -> void:
	var data:=Native.invoke("country");var country: Dictionary=data.country;var rules: Dictionary=data.rules
	app._label(self,"Government: "+str(country.get("government_type","monarchy")).capitalize())
	var options: Dictionary=Native.invoke("reform_options").get("options",{})
	for tier in range(1,6):
		app._label(self,"Reform tier %d · unlocks %d" % [tier,1400+(tier-1)*50])
		var row:=HFlowContainer.new();add_child(row)
		for id: String in rules.get("government_reforms",{}).get(str(country.government_type),{}).get(str(tier),{}):
			var spec: Dictionary=rules.government_reforms[country.government_type][str(tier)][id]
			if spec.has("tags") and not str(app.state.player_tag) in spec.tags:continue
			var active: bool=country.get("reforms",{}).get(str(tier))==id
			var immutable: bool=bool(spec.get("unchangeable",false))
			var button: Button=app._button(row,str(spec.name)+(" (enacted, unchangeable)" if active and immutable else " (enacted)" if active else ""),func():await app._act("reform",{"tier":tier,"reform":id}))
			button.name=id;button.disabled=not str(options.get(id,{}).get("reason","")).is_empty()
			button.icon=app._texture("res://Assets/ui/laws/administration.png");button.expand_icon=true;button.add_theme_constant_override("icon_max_width",24)
			button.tooltip_text=str(spec.get("description",""))+"\nAnnual reward: %s\n%.2f gold / %.2f prestige. One reform per tier; 365-day replacement cooldown.\n%s" % [str(spec.get("annual_reward",{})),float(spec.gold)*(1+float(country.get("inflation",0))/100),float(spec.prestige)*(1+float(country.get("corruption",0))/100+(0.25 if int(country.get("bankrupt_until",-1))>int(app.state.day) else 0)),options.get(id,{}).get("reason","")]+Gate.effects(spec,rules.axes)+Gate.describe(spec,rules.axes)
			if spec.get("annual_reward",{}).has("imperial_support"):
				button.tooltip_text+="\nAnnual Imperial Court support: +%.0f. Allows participating in the Imperial Court." % float(spec.annual_reward.imperial_support)
			if immutable:button.tooltip_text=button.tooltip_text.replace("365-day replacement cooldown.","Special reform is permanently fixed.")
			if immutable:button.tooltip_text+="\nCannot be replaced within this government. Changing government form removes it; a monarchy may select it again."
		add_child(HSeparator.new())
