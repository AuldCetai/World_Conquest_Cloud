extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var failures:=0
func check(ok: bool, label: String) -> void:
	if not ok:failures+=1;printerr("FAIL ",label)
func _initialize() -> void:run.call_deferred()
func dismiss(response: Dictionary) -> Dictionary:
	for i in 30:
		var pending: Array=response.get("pending_events",response.get("events",[]))
		if pending.is_empty():break
		var type: String=pending[0].get("type","")
		response=Native.invoke("event",{"option":0 if type in ["choice","jp_choice","ai_diplomacy"] else -1})
	return response
func run() -> void:
	var args:=Native.rules()
	args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json")
	args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json";args.country="JASH";args.seed=235
	var response:=Native.invoke("start",args)
	check(response.get("ok",false),"Start for monthly integration")
	if failures:printerr(response);quit(1);return
	response=dismiss(response)
	var intervals:=[]
	for i in 35:
		var began:=Time.get_ticks_usec()
		response=dismiss(Native.invoke("advance",{"days":1}))
		intervals.append((Time.get_ticks_usec()-began)*.001)
		if not response.get("ok",false):check(false,str(response));break
	check(int(response.get("day",0))>=36,"Crosses a real monthly tick")
	var saved: Dictionary=Native.invoke("save").get("state",{})
	check(int(saved.get("last_growth_reserves_month",-1))>=2,"Monthly population-to-manpower diversion executed")
	check(int(saved.get("mandate_state",{}).get("last_month",-1))>=2,"Monthly Mandate executed")
	var valid:=true
	for country: Dictionary in saved.get("countries",{}).values():
		if country.get("manpower",0)<0 or country.get("manpower",0)>country.get("manpower_capacity",0):valid=false
	check(valid,"All reserves remain nonnegative and capped")
	intervals.sort()
	print("35-day integration, failures=",failures,"; full native request incl JSON decode, unpaired ms: median=",intervals[17]," p95=",intervals[33]," max=",intervals[-1])
	quit(1 if failures else 0)
