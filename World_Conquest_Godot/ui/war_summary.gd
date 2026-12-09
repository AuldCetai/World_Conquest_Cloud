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
	app._label(self, "Battle reports")
	for battle: Dictionary in report.get("battles", []):
		app._label(self, str(app.map_catalog.provinces.get(battle.province, {}).get("name", battle.province)))
		for round: Dictionary in battle.get("history", []):
			app._label(self, "Day %d, %s: %s" % [round.day, round.round, str(round.losses)])

func _known(value: Variant) -> String:
	return "??" if value == null else str(value)
