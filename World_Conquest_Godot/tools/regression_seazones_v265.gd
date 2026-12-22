extends SceneTree
## Production native API, disposable campaigns; no user save files written.
const Native=preload("res://ui/native_campaign.gd")
var previous:=""
var failures:=0
var checks:=0
func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--previous-map="):previous=arg.trim_prefix("--previous-map=")
	run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:failures+=1;printerr("FAIL ",label)
func args_for(path: String) -> Dictionary:
	var args:=Native.rules()
	args.map_json=FileAccess.get_file_as_string(path);args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
	args.country="JASH";args.seed=235;args.default_reveal_map=false
	return args
func run() -> void:
	var args:=args_for("res://data/scenarios/japan_1400/campaign_frontier.json")
	var response:=Native.invoke("start",args)
	check(response.get("ok",false),"Start consolidated sea setup")
	if failures:printerr(response);quit(1);return
	for i in 20:
		if response.get("events",[]).is_empty():break
		response=Native.invoke("event",{"option":0})
	var day:=int(response.day)
	response=Native.invoke("advance",{"days":1})
	check(response.get("ok",false) and int(response.day)==day+1,"Daily calculations complete")
	args.save_json=Native.invoke_raw("save")
	check(Native.invoke("load",args).get("ok",false),"New setup save/load round trip")
	if not previous.is_empty():
		check(Native.invoke("start",args_for(previous)).get("ok",false),"Pre-merge setup starts in isolated fixture")
		args.save_json=Native.invoke_raw("save")
		var refused:=Native.invoke("load",args)
		check(not refused.get("ok",true) and str(refused.get("message","")).contains("does not match"),"Pre-merge save explicitly refused on consolidated setup")
	print("PASS " if failures==0 else "FAIL ",checks," seazone native checks; ",failures," failures")
	quit(0 if failures==0 else 1)
