extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
var previous:=""
func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--previous-map="):previous=arg.trim_prefix("--previous-map=")
	run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func payload(path: String) -> Dictionary:
	var args:=Native.rules()
	args.map_json=FileAccess.get_file_as_string(path)
	args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
	args.country="JASH";args.seed=235;args.default_reveal_map=false
	args.japan_events_json=FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	args.frontier_events_json=FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	return args
func run() -> void:
	check(Native.invoke("ping").get("port_revision")==264,"Production DLL revision 264")
	var args:=payload("res://data/scenarios/japan_1400/campaign_frontier.json")
	var response:=Native.invoke("start",args)
	check(response.get("ok",false),"Start current province setup")
	if failures:printerr(response.get("message",""));quit(1);return
	var intervals:=[]
	for i in 32:
		# Modal events intentionally pause advancement; answer them as the UI does.
		for pending in 30:
			if response.get("pending_events",response.get("events",[])).is_empty():break
			response=Native.invoke("event",{"option":0})
			if not response.get("ok",false):break
		var begin:=Time.get_ticks_usec()
		response=Native.invoke("advance",{"days":1})
		intervals.append((Time.get_ticks_usec()-begin)*.001)
		if not response.get("ok",false):printerr(response.get("message",""));break
	check(response.get("ok",false) and int(response.day)>=33,"Daily and monthly calculations complete on rebuilt map")
	var save:=Native.invoke_raw("save")
	args.save_json=save
	check(Native.invoke("load",args).get("ok",false),"Current setup save/load round trip")
	check(Native.invoke("country").get("rules",{}).get("axes",[]).size()==4,"Values retained after load")
	if not previous.is_empty():
		var old:=payload(previous)
		check(Native.invoke("start",old).get("ok",false),"Original setup starts in disposable fixture")
		args.save_json=Native.invoke_raw("save")
		var refused:=Native.invoke("load",args)
		check(not refused.get("ok",true) and str(refused.get("message","")).contains("does not match"),"Old province setup save explicitly refused")
	intervals.sort()
	print("Unpaired 32-day native smoke, ms median=",(intervals[15]+intervals[16])*.5," p95=",intervals[29]," max=",intervals[-1],"; includes snapshots, no GUI")
	print("PASS " if failures==0 else "FAIL ",checks," v264 campaign checks; ",failures," failures")
	quit(0 if failures==0 else 1)
