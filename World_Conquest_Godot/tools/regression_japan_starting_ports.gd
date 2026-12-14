extends SceneTree
## In-memory A/B opening, legacy restore and first month. No campaign files written.
## engine/Godot.exe --headless --path . --script res://tools/regression_japan_starting_ports.gd
const Native = preload("res://ui/native_campaign.gd")
const REGION := "res://data/scenarios/japan_1400/"
var rules: Dictionary
var errors := 0
var checks := 0

func _initialize() -> void:
	run.call_deferred()

func check(ok: bool, label: String) -> bool:
	checks += 1
	if not ok:
		errors += 1
		printerr("FAIL ", label)
	return ok

func restore(raw: String) -> Dictionary:
	var request := rules.duplicate()
	request.save_json = raw
	var result := Native.invoke("load", request)
	check(result.get("ok",false), "Restore campaign " + str(result.get("message","")))
	return result

func port_levels(world: Dictionary) -> Dictionary:
	var levels := {}
	for id: String in world.provinces:
		var level := int(world.provinces[id].buildings.get("Harbor",0))
		if level > 0: levels[id] = level
	return levels

func opening_gold(world: Dictionary, tag: String) -> int:
	# Campaign start already posts January's income and upkeep for the
	# player. The other Japanese clans have their payday on the tenth.
	var country: Dictionary = world.countries[tag]
	var gold := roundi(float(country.treasury) * 100)
	if world.economy.paid.has(tag):
		var report: Dictionary = country.last_economy_report
		var net := roundi(float(report.net) * 100)
		check(net == roundi((float(report.income) - float(report.upkeep)) * 100), "Opening budget balances " + tag)
		gold -= net
	return gold

func january_totals() -> Dictionary:
	var world: Dictionary = Native.invoke("save").state
	var totals := {"income":0.0, "upkeep":0.0, "net":0.0, "trade":0.0}
	for tag: String in world.economy.paid:
		var report: Dictionary = world.countries[tag].last_economy_report
		for key: String in totals:
			totals[key] += float(report[key])
	check(world.economy.paid.has(rules.country) and world.economy.paid.size() >= 30, "January paydays")
	check(roundi((totals.income - totals.upkeep) * 100) == roundi(totals.net * 100), "January totals balance")
	var player: Dictionary = world.countries[rules.country]
	return {"all":totals, "player":player.last_economy_report, "gold":player.treasury}

func first_month(state: Dictionary) -> Dictionary:
	var january := {}
	for step in 64:
		if not check(state.get("ok",false), "January simulation " + str(state.get("message",""))): return {}
		# Read all January receipts before the player collects on 1 February.
		if int(state.day) == 31 and january.is_empty(): january = january_totals()
		if int(state.day) >= 32:
			check(int(state.date.month) == 2 and int(state.date.day) == 1, "Reached 1 February")
			check(not state.get("game_over",false), "Campaign still active")
			return january
		if not state.get("events",[]).is_empty():
			var choice: Dictionary = state.events[0]
			var option := 0
			if choice.type == "jp_choice" and not choice.options[0].enabled: option = 1
			state = Native.invoke("event", {"option":option})
		else:
			var target := 31 if january.is_empty() else 32
			state = Native.invoke("advance", {"days":target-int(state.day),"compact_snapshot":true})
	check(false, "January made no progress")
	return {}

func compare_budgets(before: Dictionary, after: Dictionary) -> void:
	if not check(not before.is_empty() and not after.is_empty(), "Both January receipts captured"): return
	for scope: String in ["all","player"]:
		var metrics := PackedStringArray()
		for key: String in ["income","upkeep","net","trade","shogun_tariff"]:
			if not before[scope].has(key): continue
			metrics.append("%s %.2f -> %.2f" % [key, before[scope][key], after[scope][key]])
		print("January ", scope, " | ", ", ".join(metrics))
	print("31 January ", rules.country, " treasury %.2f -> %.2f" % [before.gold, after.gold])

func run() -> void:
	rules = Native.rules()
	rules.map_json = FileAccess.get_file_as_string(REGION + "map.json")
	rules.country = "JASH"
	rules.seed = 235
	var config := Native.read_json("res://data/content/trade_type_1.json")
	var baseline := rules.duplicate()
	# Keep all numeric tokens intact for the native parser.
	baseline.economy_rules_json = rules.economy_rules_json.replace('"japan_opening_harbors"', '"unused_starting_ports"')
	if not check(Native.invoke("start",baseline).get("ok",false), "Start without ports"):
		quit(1)
		return
	var old_save := Native.invoke_raw("save")
	var old_world: Dictionary = JSON.parse_string(old_save).state
	check(port_levels(old_world).is_empty(), "No ports in baseline")
	var legacy := restore(old_save)
	if not legacy.get("ok",false):
		quit(1)
		return
	check(port_levels(Native.invoke("save").state).is_empty(), "Old save stays free of starting ports")
	var january_before := first_month(legacy)
	if not check(Native.invoke("start",rules).get("ok",false), "New Japan start"):
		quit(1)
		return
	var raw := Native.invoke_raw("save")
	var world: Dictionary = JSON.parse_string(raw).state
	var levels := port_levels(world)
	check(levels.size() == config.japan_opening_harbors.size(), "All configured ports founded")
	check(levels.size() > 50 and levels.size() < config.japan_coast.size(), "Substantial but partial coastline")
	for id: String in world.provinces:
		var buildings: Dictionary = world.provinces[id].buildings.duplicate()
		buildings.erase("Harbor")
		check(buildings == old_world.provinces[id].buildings, "Other buildings retained " + id)
	check(world.economy.paid == old_world.economy.paid and world.economy.paid.has(rules.country), "Same opening paydays")
	for tag: String in world.countries:
		check(opening_gold(world,tag) == opening_gold(old_world,tag), "Free opening before January payment " + tag)
	var sites := {}
	for row: Dictionary in Native.read_json(REGION + "harbors.json").harbors:
		if row.connector.size() >= 2: sites[row.province] = true
	var fishing: Dictionary = Native.read_json(REGION + "fishing.json").sites
	var regions := {}
	var owners := {}
	var tracks := 0
	var total := 0
	var net := 0.0
	# Inspect all port economies, then restore the actual fogged start.
	Native.invoke("developer_option", {"option":"reveal_map","enabled":true})
	for id: String in levels:
		var province: Dictionary = world.provinces[id]
		var level: int = levels[id]
		check(level == int(config.japan_opening_harbors.get(id,0)) and level <= 3, "Opening level " + id)
		check(sites.has(id) and config.japan_coast.has(id) and province.habitable and
			not province.water and province.owner != "Neutral" and province.controller == province.owner, "Controlled coast " + id)
		regions[province.region] = true
		owners[province.owner] = true
		total += level
		if not fishing.get(id,[]).is_empty(): tracks += 1
		var view := Native.invoke("inspect", {"province":id})
		check(view.has("harbor_net") and view.get("harbor_goods",{}).get("fish",0) > 0, "Active production " + id)
		net += float(view.get("harbor_net",0))
	check(net > 0 and tracks > levels.size() * .9, "Positive aggregate net and fishing coverage")
	check(regions.size() == 8, "All Japanese regions")
	for id: String in config.japan_coast:
		check(owners.has(world.provinces[id].owner), "Every coastal clan has a port " + id)
	print("Opening ports 0 -> ", levels.size(), ", levels ", total, ", owners ", owners.size(),
		", regions ", regions.size(), ", fishing sites ", tracks, ", local net/month %.2f" % net)
	var restored := restore(raw)
	if not restored.get("ok",false):
		quit(1)
		return
	check(port_levels(Native.invoke("save").state) == levels, "Exact levels restored")
	compare_budgets(january_before, first_month(restored))
	print("Japan opening ports ", checks, " checks, ", errors, " errors")
	quit(1 if errors else 0)
