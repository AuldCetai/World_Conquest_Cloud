extends SceneTree
## Disposable native-API checks of fetched frontier integration and old charts.
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var faults:=0
func _initialize() -> void: run.call_deferred()
func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok: faults+=1;printerr("FAIL ",label)
func payload(chart: String, tag: String) -> Dictionary:
	var data:=Native.rules()
	data.map_path="res://data/scenarios/japan_1400/"+chart
	data.map_json=FileAccess.get_file_as_string(data.map_path)
	data.country=tag;data.seed=20261219
	data.japan_events_json=FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json")
	data.frontier_events_json=FileAccess.get_file_as_string("res://data/events/frontier_events.json")
	return data
func run() -> void:
	check(Native.invoke("ping").get("port_revision")==260,"Installed native DLL matches v260")
	for tag: String in ["PSUG","XNYU","VDAI","TSIR"]:
		var args:=payload("campaign_frontier.json",tag)
		var state:=Native.invoke("start",args)
		check(state.get("ok",false) and state.get("player_tag")==tag,"Frontier start "+tag)
		var court:=Native.invoke("imperial_court")
		check(not court.get("member",true),"Independent frontier court "+tag)
		var pool:=Native.invoke("ronins")
		check(pool.get("mercenary_available",false) and not pool.get("ronin_available",true),"Regional pool gates "+tag)
		var company:=""
		for row: Dictionary in pool.get("companies",[]):
			if row.get("kind")=="mercenary" and row.get("quote",{}).get("can_gold",false): company=row.id;break
		check(not company.is_empty(),"Affordable mercenary offered "+tag)
		if not company.is_empty():
			check(Native.invoke("hire_ronin",{"company":company,"contract":"gold"}).get("ok",false),"Frontier hires mercenary "+tag)
		var saved:=Native.invoke_raw("save")
		args.save_json=saved
		var loaded:=Native.invoke("load",args)
		if not loaded.get("ok",false):printerr("LOAD DETAILS ",tag," ",loaded)
		check(loaded.get("ok",false),"Frontier save/load "+tag)
	var old:=payload("map.json","JASH")
	check(Native.invoke("start",old).get("ok",false),"Original chart starts")
	var original_raw:=Native.invoke_raw("save")
	var original: Dictionary=JSON.parse_string(original_raw)
	check(original.get("state",{}).get("provinces",{}).size()==663,"Original chart retains 663 IDs")
	Native.invoke("start",payload("campaign_frontier.json","JASH"))
	old.save_json=original_raw
	check(Native.invoke("load",old).get("ok",false),"Original chart loads after expanded chart")
	print("PASS " if faults==0 else "FAIL ",checks," v260 regional checks; ",faults," failures")
	quit(0 if faults==0 else 1)
