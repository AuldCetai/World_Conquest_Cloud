extends SceneTree
## Disposable campaign, no game UI or drawing. Load in a fresh headless process.
## --script res://tools/benchmark_ocean_sim.gd -- --smoke [--days=365] [--batch=1 | --max-speed]
const Native = preload("res://ui/native_campaign.gd")
const MAP := "res://data/scenarios/japan_1400/campaign_frontier.json"
var state: Dictionary = {}
var event_count := 0
var days := 365
var batch := 1
var adaptive := false

func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	if not "--smoke" in args or DisplayServer.get_name() != "headless":
		quit(2)
		return
	adaptive = "--max-speed" in args
	for arg in args:
		if arg.begins_with("--days="): days = int(arg.get_slice("=", 1))
		if arg.begins_with("--batch="): batch = int(arg.get_slice("=", 1))
	if adaptive and batch != 1:
		quit(2)
		return
	if days < 1 or days > 3650 or batch < 1 or batch > 8:
		quit(2)
		return
	run.call_deferred()

func accept(reply: Dictionary) -> bool:
	if not reply.get("ok", false) or not reply.has("map_frame"):
		printerr("Campaign error ", reply.get("message", "Missing map frame"))
		return false
	if reply.has("map_base"):
		var reused: Array = reply.get("reuse_map", [])
		var patches: Dictionary = reply.get("map_delta", {})
		if reply.map_base != state.map_frame or not state.has_all(reused) or not state.has_all(patches.keys()):
			printerr("Unexpected map delta")
			return false
		for layer: String in reused: reply[layer] = state[layer]
		if not patches.is_empty() and not reply.has("_patch_base"):
			Native.prepare_patches(reply, state)
		for key in ["map_delta", "_patch_base", "map_base", "reuse_map"]: reply.erase(key)
	state = reply
	return true

func drain_events() -> bool:
	for i in 64:
		var pending: Array = state.get("events", state.get("pending_events", []))
		if pending.is_empty(): return true
		var e: Dictionary = pending[0]
		var option := -1
		if e.get("type") in ["jp_choice", "choice", "ai_diplomacy"]:
			option = 0
			for k in e.get("options", []).size():
				if e.options[k].get("enabled", true):
					option = k
					break
		var payload := {"option": option}
		if state.has("known"):
			payload.prime_map = true
		else:
			payload.merge({"compact_snapshot": true, "map_delta": true, "map_base": int(state.map_frame)})
		if not accept(Native.invoke("event", payload)): return false
		event_count += 1
	printerr("Event limit reached")
	return false

func advance(count: int) -> bool:
	# Production worker + map deltas + JSON decode, independent of screen refresh.
	var reply := Native.invoke("advance_background", {"days": count, "map_overlay": "",
		"compact_snapshot": true, "map_delta": true, "map_base": int(state.map_frame)})
	if not reply.get("ok", false):
		printerr("Could not start day ", reply.get("message"))
		return false
	while true:
		reply = Native.poll_advance(state)
		if not reply.get("pending", false): return accept(reply)
		OS.delay_usec(100)
	return false

func stats(samples: Array[float]) -> Dictionary:
	samples.sort()
	var n := samples.size()
	if n == 0: return {"n": 0}
	return {"n": n, "mean_ms": samples.reduce(func(a,b):return a+b, 0.)/n,
		"p50_ms": samples[ceili(.5*n)-1], "p95_ms": samples[ceili(.95*n)-1],
		"p99_ms": samples[ceili(.99*n)-1], "max_ms": samples.back()}

func run() -> void:
	var cpu := Native.invoke("ping")
	if not cpu.get("ok",false):
		printerr("Native DLL missing")
		quit(1)
		return
	print("CPU ", OS.get_processor_name(), " ", JSON.stringify(cpu))
	var args := Native.rules()
	args.merge({"map_json":FileAccess.get_file_as_string(MAP), "map_path":MAP,
		"country":"JASH", "seed":235, "difficulty":"Normal", "prime_map":true, "default_reveal_map":false,
		"campaign_options":{"world_events":"random", "formables":"plausible"},
		"japan_events_json":FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json"),
		"frontier_events_json":FileAccess.get_file_as_string("res://data/events/frontier_events.json")})
	var start := Time.get_ticks_usec()
	if not accept(Native.invoke("start",args)):
		quit(1)
		return
	var startup_ms := (Time.get_ticks_usec() - start) * .001
	args.clear()
	if not drain_events():
		quit(1)
		return
	var first := int(state.day)
	var end := first + days
	var daily: Array[float] = []
	var settlements: Array[float] = []
	var requests: Array[float] = []
	var longest := 0.
	var slow_date := {}
	var timed_ms := 0.
	var rows := []
	var day_ms := 0.
	var batches := {}
	var began := Time.get_ticks_usec()
	while int(state.day) < end:
		var before := int(state.day)
		# Mirror the speed 5 scheduler in ui/main.gd, without frame or drawing time.
		var size := batch
		if adaptive and day_ms > 0.:
			size = clampi(roundi(250. / day_ms), 1, 8)
		var count := mini(size,end-before)
		start = Time.get_ticks_usec()
		if not advance(count) or int(state.day) <= before or int(state.day) > before + count:
			printerr("Invalid day after ",before)
			quit(1)
			return
		var elapsed := (Time.get_ticks_usec() - start) * .001
		var completed := int(state.day) - before
		if adaptive:
			var sample := elapsed/completed
			day_ms = sample if day_ms <= 0. else lerpf(day_ms,sample,.35)
		batches[completed] = int(batches.get(completed,0)) + 1
		timed_ms += elapsed
		requests.append(elapsed)
		if elapsed > longest:
			longest = elapsed
			slow_date = state.date
		if batch == 1 and not adaptive:
			# Native monthly maintenance runs on entry into the first of the month.
			if int(state.date.day) == 1: settlements.append(elapsed)
			else: daily.append(elapsed)
		rows.append([int(state.day), completed, int(state.date.day), elapsed])
		if not drain_events():
			quit(1)
			return
	var elapsed_ms := (Time.get_ticks_usec() - began) * .001
	Native.discard_decode()
	var report := {"days":days, "seed":235, "batch":"adaptive" if adaptive else str(batch), "actual_batches":batches, "events":event_count, "start_ms":startup_ms,
		"wall_ms":elapsed_ms, "advance_ms":timed_ms, "days_per_s":1000.*days/elapsed_ms,
		"ordinary":stats(daily), "first_of_month":stats(settlements), "requests":stats(requests),
		"worst_request_ended":slow_date, "end_date":state.date, "dll_sha":FileAccess.get_sha256("res://bin/world_conquest.dll"),
		"map_sha": FileAccess.get_sha256(MAP), "save_sha": Native.invoke_raw("save").sha256_text()}
	print("SAMPLES ",JSON.stringify(rows))
	print("RESULT ",JSON.stringify(report))
	quit()
