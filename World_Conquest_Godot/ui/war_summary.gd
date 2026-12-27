extends VBoxContainer

func configure(app: Control, report: Dictionary) -> void:
	var declaration: Dictionary = report.get("declaration", {})
	app._label(self, "Casus belli: " + str(declaration.get("cb", "Unknown")))
	for side: String in ["attackers", "defenders"]:
		app._label(self, side.capitalize())
		for tag: String in declaration.get(side, []):
			var row := VBoxContainer.new()
			add_child(row)
			app._nation_flag(row, tag)
			var info: Dictionary = report.get("participants", {}).get(tag, {})
			var text := "Combat casualties: %s\nArmy: %s · Manpower: %s · Exhaustion: %s" % [_known(info.get("casualties")),
				_known(info.get("men")), _known(info.get("manpower")), _known(info.get("war_exhaustion"))]
			app._label(row, text)
	app._label(self, "Battle history")
	app._label(self, "Province | Attacker casualties - Defender casualties | Warscore")
	var battles: Array = report.get("battle_history",[]).duplicate()
	battles.sort_custom(func(a: Dictionary,b: Dictionary): return int(a.get("end_day",0)) > int(b.get("end_day",0)))
	if battles.is_empty(): app._label(self,"No completed battle reports recorded.")
	for battle: Dictionary in battles:
		var row := HBoxContainer.new()
		row.name = "BattleHistoryRow"
		row.add_theme_constant_override("separation",12)
		add_child(row)
		var place: Label = app._label(row,str(app.map_catalog.provinces.get(battle.province,{}).get("name",battle.province)))
		place.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		place.mouse_filter = Control.MOUSE_FILTER_STOP
		place.tooltip_text = "Days %d-%d" % [battle.get("start_day",0),battle.get("end_day",0)]
		for side: String in ["attacker","defender"]:
			if side=="defender": app._label(row,"-")
			var loss: Label = app._label(row,str(battle.get(side+"_losses",0)))
			loss.mouse_filter = Control.MOUSE_FILTER_STOP
			loss.tooltip_text = side.capitalize()+" casualties"
			for tag: String in battle.get(side+"_breakdown",{}):
				loss.tooltip_text += "\n%s: %d" % [app.map_catalog.countries.get(tag,{}).get("short_name",tag),battle[side+"_breakdown"][tag]]
		var score: Label = app._label(row,"%+.2f warscore" % battle.get("warscore_change",0))
		score.add_theme_color_override("font_color",Color("#c8af79") if battle.get("inconclusive",false) else Color("#6fd18a") if battle.get("attacker_won",false) else Color("#f2796e"))
		score.mouse_filter = Control.MOUSE_FILTER_STOP
		score.tooltip_text = "Attacker victory" if battle.get("attacker_won",false) else "Inconclusive" if battle.get("inconclusive",false) else "Defender victory"
		score.tooltip_text += "\nActual battle-score change, from the battle attacker's perspective."

func _known(value: Variant) -> String:
	return "??" if value == null else str(value)
