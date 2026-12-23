extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1600,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app)
	for i in 20:await process_frame
	check(Native.invoke("ping").get("port_revision")==275,"Production native revision 275")
	var entry: Dictionary={}
	for e: Dictionary in app.scenarios:
		if e.id=="japan_1400":entry=e
	check(app.start_campaign(entry,"JMNG"),"Expanded campaign starts as Ming")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 25:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock()
	var saved:=Native.invoke_raw("save")
	var w: Dictionary=JSON.parse_string(saved).state
	var count:=0
	for tag: String in w.countries:
		if tag=="JMNG" or w.countries[tag].get("region_pack","")!="ming":continue
		count+=1
		var contract: Dictionary=w.nation.subjects.get(tag,{})
		check(contract.get("kind","")=="tributary" and contract.get("overlord","")=="JMNG","Chinese tributary at start: "+tag)
	check(count>0 and not w.nation.subjects.has("JMNG"),"Emperor remains independent; nonempty Chinese membership")
	var mandate: Dictionary=app.state.get("mandate",{})
	check(mandate.get("tributaries",[]).size()==count and mandate.get("vassals",[]).is_empty(),"Mandate lists Chinese commands as tributaries")
	app._clear_selection();app._open_mandate()
	for i in 10:await process_frame
	var dialog: AcceptDialog=app.get_node("MandateWindow")
	var identity: Button=dialog.find_child("EmperorCountryIdentity",true,false)
	check(identity!=null,"Emperor country identity rendered")
	if identity!=null:
		check(identity.text==str(app.state.countries.JMNG.short_name),"Emperor uses country short name")
		check(identity.icon!=null and identity.icon==app.world_map.data.flag("JMNG"),"Emperor flag uses current holder asset")
		check(identity.tooltip_text.contains("diplomacy"),"Country navigation/diplomacy retained")
	check(dialog.size.x<1600 and dialog.size.y<900,"Mandate remains viewport bounded")
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v275_mandate_gui.png")
	var args:=Native.rules();args.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json");args.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
	args.save_json=saved.replace('"kind":"tributary"','"kind":"vassal"')
	check(Native.invoke("load",args).get("ok",false),"Existing vassal campaign remains loadable")
	var old: Dictionary=Native.invoke("save").state
	var preserved:=0
	for tag: String in w.countries:
		if tag!="JMNG" and w.countries[tag].get("region_pack","")=="ming" and old.nation.subjects.get(tag,{}).get("kind","")=="vassal":preserved+=1
	check(preserved==count,"Starting setup never overwrites saved vassal contracts")
	args.save_json=saved
	check(Native.invoke("load",args).get("ok",false),"New tributary campaign round-trips")
	print("v275 native and actual GUI: ",checks," checks, ",failures," failures; Chinese tributaries: ",count)
	quit(0 if failures==0 else 1)
