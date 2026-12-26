extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
func _initialize() -> void:run.call_deferred()
func run() -> void:
	var args:=Native.rules();args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json");args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json";args.country="JMNG";args.seed=235
	if Native.invoke("ping").get("port_revision")!=282:printerr("Wrong native revision");quit(1);return
	var response:=Native.invoke("start",args)
	print("START ",response.get("ok",false))
	var quote_started := Time.get_ticks_usec()
	for i in 10: Native.invoke("map_purchase_options", {"country":"JASH"})
	print("10 map quote queries on 8043-location campaign: ", Time.get_ticks_usec() - quote_started, " us; isolated query timing, no whole-turn speed claim")
	var offers: Array = Native.invoke("estate_quests").get("offers",[])
	if offers.is_empty():printerr("FAIL no starting Estate requests");quit(1);return
	var accepted:=Native.invoke("estate_action",{"action":"diet","quest":offers[0].id})
	if not accepted.get("ok",false):printerr("FAIL Diet ",accepted);quit(1);return
	var notifications:=[]
	for i in 35:
		for j in 40:
			var pending: Array=response.get("events",response.get("pending_events",[]))
			if pending.is_empty():break
			var e: Dictionary=pending[0];print("EVENT day=",response.get("day")," type=",e.get("type")," title=",e.get("title"));notifications.append({"day":response.get("day"),"type":e.get("type"),"title":e.get("title")})
			var option:=-1
			if e.get("type") in ["jp_choice","choice","ai_diplomacy"]:
				option=0
				for k in e.get("options",[]).size():
					if e.options[k].get("enabled",true):option=k;break
			response=Native.invoke("event",{"option":option})
			if not response.get("ok",false):print("EVENT ERROR ",response.get("message"));quit(1);return
		response=Native.invoke("advance",{"days":1,"compact_snapshot":true})
		if not response.get("ok",false):
			print("FAIL advance step ",i," ",response.get("message"));quit(1);return
		if i%30==0:print("DAY ",response.get("day"))
		await process_frame
	print("PASS 35 daily advances without calculation errors; final day ",response.get("day"),"; legitimate events ",notifications.size())
	args.save_json=Native.invoke_raw("save")
	var loaded:=Native.invoke("load",args)
	if not loaded.get("ok",false):printerr("FAIL late save reload ",loaded.get("message"));quit(1);return
	print("PASS day-36 campaign save reloads under strict workforce and Estate quest validation")
	var quests:=Native.invoke("estate_quests")
	if quests.active.is_empty() and quests.history.is_empty():printerr("FAIL lost Estate quest");quit(1);return
	print("PASS campaign retains active or resolved Estate request")
	quit()
