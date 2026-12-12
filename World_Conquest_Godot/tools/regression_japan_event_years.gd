extends SceneTree
# Exercise unmodified event weights and cash flows, including a real old save.
const Native = preload("res://ui/native_campaign.gd")
var decisions := 0
var reloads := 0
var types := {}
var rules: Dictionary

func _initialize() -> void:
	run.call_deferred()

func fail(reason: String) -> void:
	printerr(reason)
	quit(1)

func restore() -> Dictionary:
	var request := rules.duplicate()
	request.save_json = Native.invoke_raw("save")
	reloads += 1
	var response := Native.invoke("load", request)
	if not response.get("ok",false): printerr("At reload ",reloads," ",Native.invoke("save").state.peace.ai)
	return response

func run() -> void:
	rules = Native.rules()
	rules.map_json = FileAccess.get_file_as_string("res://data/scenarios/japan_1400/map.json")
	rules.country = "JASH"
	rules.seed = 235
	var state := Native.invoke("start",rules)
	if not state.get("ok",false): return fail(state.get("message","Failed to start"))
	rules.japan_events_json = FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	state = restore()
	var months := 0
	var last := -10
	for step in 1600:
		if not state.get("ok",false): return fail(str(state.get("message","Failed at step "+str(step))))
		if state.get("game_over",false): break
		if not state.events.is_empty():
			var item: Dictionary = state.events[0]
			var option := 0
			if item.type == "jp_choice":
				var now := int(state.date.year)*12+int(state.date.month)
				if now-last < 3: return fail("Cooldown violated")
				last = now
				option = decisions%2
				if not item.options[option].enabled: option = 1-option
				if not item.options[option].enabled: return fail("Unanswerable "+item.id)
				decisions += 1
				types[item.category] = true
			state = Native.invoke("event",{"option":option})
			if item.type == "jp_choice" and (state.get("events",[]).is_empty() or state.events[0].type!="jp_outcome"):
				return fail("Could not resolve "+item.id)
			continue
		if int(state.day)>=3653: break
		var elapsed := (int(state.date.year)-1400)*12+int(state.date.month)-1
		if elapsed >= months+12:
			months = elapsed
			print("Month ",months,", decisions ",decisions)
			state = restore()
			continue
		state = Native.invoke("advance",{"days":60,"compact_snapshot":true})
	print("Campaign day ",state.day,", decisions ",decisions,", categories ",types.size(),", loads ",reloads)
	if int(state.day)<3653 or decisions<1 or reloads<5: return fail("Short simulation")
	quit(0)
