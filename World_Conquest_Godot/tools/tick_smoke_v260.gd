extends SceneTree
## Short production-API smoke probe, not the prior one-hour performance acceptance.
const Native=preload("res://ui/native_campaign.gd")
func _initialize() -> void:run.call_deferred()
func run() -> void:
	var payload:=Native.rules()
	for e: Dictionary in Native.read_json("res://data/scenarios/index.json").scenarios:
		if e.id=="japan_1400":payload.map_json=FileAccess.get_file_as_string(e.map)
	payload.japan_events_json=FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	payload.frontier_events_json=FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	payload.country="JASH";payload.seed=20261219
	var state:=Native.invoke("start",payload)
	var samples:=[]
	for i in 40:
		for pending in 64:
			if state.get("events",[]).is_empty():break
			var choice:=0
			var options: Array=state.events[0].get("options",[])
			for j in options.size():
				if options[j].get("enabled",true):choice=j;break
			state=Native.invoke("event",{"option":choice})
		if not state.get("ok",false):printerr("FAIL ",state);quit(1);return
		var before:=int(state.day)
		var t:=Time.get_ticks_usec()
		var raw:=Native.invoke_raw("advance",{"days":1,"compact_snapshot":true})
		var ms:=(Time.get_ticks_usec()-t)*.001
		state=JSON.parse_string(raw)
		if not state.get("ok",false) or int(state.day)!=before+1:printerr("FAIL Tick smoke did not advance");quit(1);return
		samples.append(ms)
	samples.sort()
	var report:={"scope":"40-day headless production native API including compact snapshot/serialization; JSON decoding, rendering and UI excluded. New starting population/buildings differ from prior benchmark, so not a paired speed comparison.","days":40,"mean_ms":0.,"median_ms":(samples[19]+samples[20])*.5,"p95_ms":samples[37],"worst_ms":samples[-1],"samples_ms_sorted":samples}
	for v: float in samples:report.mean_ms+=v/40.
	DirAccess.make_dir_recursive_absolute("res://reports/v260")
	FileAccess.open("res://reports/v260/tick_smoke.json",FileAccess.WRITE).store_string(JSON.stringify(report,"  "))
	print("PASS Tick smoke ",JSON.stringify(report));quit(0)
