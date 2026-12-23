extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var failures:=0
var checks:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok: failures+=1;printerr("FAIL ",label)
func payload(path: String) -> Dictionary:
	var args:=Native.rules()
	args.map_json=FileAccess.get_file_as_string(path)
	args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
	args.country="JASH";args.seed=235
	return args
func dismiss(response: Dictionary) -> Dictionary:
	for i in 30:
		var pending: Array=response.get("pending_events",response.get("events",[]))
		if pending.is_empty():break
		var type: String=pending[0].get("type","")
		response=Native.invoke("event",{"option":0 if type in ["choice","jp_choice","ai_diplomacy"] else -1})
	return response
func run() -> void:
	var args:=payload("res://data/scenarios/japan_1400/campaign_frontier.json")
	check(Native.invoke("ping").get("port_revision")==268,"Unchanged production simulation DLL")
	var response:=Native.invoke("start",args)
	check(response.get("ok",false),"Restored checkpoint starts with current rules")
	if failures:printerr(response.get("message",""));quit(1);return
	var saved:=Native.invoke("save")
	var world: Dictionary=saved.state
	check(world.provinces.size()==8067 and world.get("province_setup_revision")==272,"Explicit restored setup")
	check(world.get("expansion_model_version")==1 and world.has("mandate_state"),"Settlement/manpower and Mandate retained")
	check(Native.invoke("country").get("rules",{}).get("axes",[]).size()==4,"Values retained")
	response=dismiss(response)
	for i in 32:
		response=dismiss(Native.invoke("advance",{"days":1}))
		if not response.get("ok",false):break
	check(response.get("ok",false) and int(response.get("day",0))>=33,"Restored geography completes daily/monthly work")
	saved=Native.invoke("save")
	args.save_json=Native.invoke_raw("save")
	var loaded:=Native.invoke("load",args)
	if not loaded.get("ok",false):printerr("LOAD ERROR ",loaded.get("message",""))
	check(loaded.get("ok",false),"New campaign saves round-trip")
	var previous:=payload("C:/Riski/backups/before_v272_map_restore/data/scenarios/japan_1400/campaign_frontier.json")
	previous.coastal_ports=Native.read_json("C:/Riski/backups/before_v272_map_restore/data/scenarios/japan_1400/coastal_ports.json").coastal_provinces
	check(Native.invoke("start",previous).get("ok",false),"Previous setup starts only in disposable fixture")
	args.save_json=Native.invoke_raw("save")
	var refused:=Native.invoke("load",args)
	check(not refused.get("ok",true) and str(refused.get("message","")).contains("does not match"),"Reduced-map saves explicitly refused")
	print("v272 native/map integration: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
