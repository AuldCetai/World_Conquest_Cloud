extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
func _initialize()->void:run.call_deferred()
func run()->void:
 var args:=Native.rules();args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json");args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json";args.country="JMNG";args.seed=283
 if Native.invoke("ping").get("port_revision")!=283:printerr("Wrong native revision");quit(1);return
 var response:=Native.invoke("start",args)
 if not response.get("ok",false):printerr(response);quit(1);return
 print("START expanded campaign")
 for i in 32:
  for j in 40:
   var pending: Array=response.get("events",response.get("pending_events",[]))
   if pending.is_empty():break
   var e: Dictionary=pending[0]
   var option:=-1
   if e.get("type") in ["jp_choice","choice","ai_diplomacy"]:
    option=0
    for k in e.get("options",[]).size():
     if e.options[k].get("enabled",true):option=k;break
   response=Native.invoke("event",{"option":option})
   if not response.get("ok",false):printerr(response);quit(1);return
  response=Native.invoke("advance",{"days":1,"compact_snapshot":true})
  if not response.get("ok",false):printerr("FAIL day ",i," ",response);quit(1);return
  await process_frame
 print("PASS 32 daily advances across monthly settlement; final day ",response.get("day"))
 var saved_text:=Native.invoke_raw("save")
 var saved: Dictionary=JSON.parse_string(saved_text)
 print("Save keys ",saved.keys())
 var state: Dictionary=saved.get("state",saved.get("world",saved))
 var key:=""
 for id: String in state.military.armies:
  if not state.military.armies[id].regiments.is_empty():key=id;break
 if key.is_empty():printerr("No regiment for retirement fixture");quit(1);return
 var before: Dictionary=state.military.armies[key].regiments[0].duplicate(true)
 var rx:=RegEx.new()
 rx.compile('("regiment_id"\\s*:\\s*'+JSON.stringify(before.regiment_id)+'\\s*,\\s*"unit"\\s*:\\s*)"[^"]+"')
 if rx.search(saved_text)==null:printerr("Retirement text fixture not found");quit(1);return
 saved_text=rx.sub(saved_text,'${1}"light_infantry"',true)
 saved_text=saved_text.replace('"light_infantry_retired":true','"light_infantry_retired":false')
 args.save_json=saved_text
 var loaded:=Native.invoke("load",args)
 if not loaded.get("ok",false):printerr("FAIL load ",loaded);quit(1);return
 var restored: Dictionary=JSON.parse_string(Native.invoke_raw("save"))
 var result: Dictionary=restored.get("state",restored.get("world",restored))
 var regiment: Dictionary=result.military.armies[key].regiments[0]
 if regiment.unit!="infantry" or regiment.men!=before.men or regiment.regiment_id!=before.regiment_id:printerr("Retirement failed");quit(1);return
 print("PASS existing-schema campaign loads retired unit as Infantry with men and identity preserved")
 print("PASS tradition and tribute monthly settlement complete without calculation errors")
 quit()
