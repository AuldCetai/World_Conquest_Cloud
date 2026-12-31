extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var output: String
var governor:=false
var checks:=0
var failures:=0
func check(ok: bool, label: String)->void:
	checks+=1
	if not ok: failures+=1;push_error("FAIL "+label)
	else:print("PASS "+label)
func frames(n: int=8)->void:
	for i in n:await process_frame
func shot(file: String)->void:
	if output.is_empty() or DisplayServer.get_name()=="headless":return
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(output.path_join(file))
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func run()->void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="):output=arg.trim_prefix("--qa-output=")
		if arg=="--governor":governor=true
	if "--smoke" not in OS.get_cmdline_user_args():quit(2);return
	create_timer(100).timeout.connect(func():quit(3))
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JM01" if governor else "JMNG"),"Current expanded campaign starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames()
	var mandate: Dictionary=Native.invoke("mandate_status").get("mandate",{})
	check(not mandate.is_empty(),"Real tributary can open Mandate")
	app._open_mandate();await frames(15)
	var dialog: AcceptDialog=app.get_node("MandateWindow")
	var court=dialog.get_node("MandateCourt")
	check(court.stage.get_node("MandateBackground").texture!=null,"Generated imperial frame loaded")
	check(court.find_child("EmperorPainting",true,false).texture!=null,"Emperor portrait loaded")
	check(court.tributary_rows.size()==mandate.get("tributaries",[]).size(),"Only actual tributaries listed")
	var no_commands:=true
	for label: Label in court.find_children("*","Label",true,false):
		if "Vassal commands" in label.text:no_commands=false
	check(no_commands,"Vassal commands section removed")
	check(absf(court.find_child("MandateProgress",true,false).value-float(mandate.mandate))<=.0051,"Progress bar uses live Mandate")
	check(court.find_child("ReformThreshold75",true,false)!=null,"75-point threshold marker present")
	check(court.find_child("MandateReform7",true,false)!=null,"All seven real reform controls retained")
	check(court.find_child("MandateReform7",true,false).disabled,"Final reform unavailable initially")
	check(not court.find_child("MandateScore",true,false).tooltip_text.is_empty(),"Mandate gain breakdown tooltip retained")
	check(court.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Court tooltip text white")
	if court.tributary_rows.size()>0:
		check(court.tributary_rows[0].size.y<70,"Tributary rows stay compact with visible percentages")
		var first: Control=court.tributary_rows[0]
		court.search.text="!not a nation!";court.search.text_changed.emit(court.search.text)
		check(not first.visible,"Search filters tributary rows")
		court.search.text="";court.search.text_changed.emit("")
		check(first.visible,"Clearing search restores tributary rows")
		court._sort_rows();await frames()
		court._sort_rows();await frames()
	await shot("mandate.png")
	court.find_child("ReviewImperialReserves",true,false).pressed.emit()
	await frames()
	print("Reserves ",JSON.stringify(mandate.reserves))
	check(mandate.reserves.total.population>mandate.reserves.crown.population*4,"Realm exceeds direct population fourfold")
	var call_silver:Button=court.find_child("Request_silver",true,false)
	check(call_silver.disabled==governor,"Only throne can request silver")
	await shot("reserves.png")
	court._close_district()
	await frames()
	var districts:Dictionary=mandate.provincial_book.districts
	check(districts.size()==16,"Sixteen regional jurisdictions")
	check(districts.JM01.crisis,"Yan contests the succession")
	print("Initial districts ",JSON.stringify(districts.keys()))
	var inspect:Button=court.find_child("Council_JM01",true,false)
	check(inspect!=null,"Annual council available")
	inspect.pressed.emit()
	await frames()
	await shot("yan.png")
	var levy:Button=court.find_child("Charge_relief",true,false)
	check(levy!=null and not levy.disabled,"Relief selectable")
	levy.pressed.emit()
	await frames()
	var after:Dictionary=Native.invoke("mandate_status").mandate
	check(after.provincial_book.districts.JM01.days==365,"One year in force")
	check(after.mandate==mandate.mandate-(0 if governor else 2),"Correct account charged")
	check(levy.disabled,"Cannot issue a duplicate")
	check(after.provincial_book.districts.JM01.dues==4,"Dues reduced to 4%")
	await shot("issued.png")
	court._open_district("JM02")
	await frames()
	check(court.find_child("Charge_audit",true,false).disabled==governor,"Jurisdiction permission")
	court._open_reserves()
	await frames()
	if not governor:
		court.find_child("Request_silver",true,false).pressed.emit()
		await frames()
		var result:Dictionary=Native.invoke("mandate_status").mandate.reserves
		check(result.cooldown==365 and result.crown.gold>mandate.reserves.crown.gold,"Annual call transferred silver")
		# The earlier council action can settle unrelated estate quest rewards.
		# Compare the two sides of the actual requisition, within this day.
		check(absf(result.total.gold-after.reserves.total.gold)<.001,"No money created")
		check(court.find_child("Request_silver",true,false).disabled,"Annual lock")
	for bounds: Vector2i in [Vector2i(1024,768),Vector2i(1920,1080)]:
		root.size=bounds;root.content_scale_size=bounds;await frames(12);court.fit_window();await frames()
		# The campaign fits a 1400x820 virtual canvas on smaller monitors.
		# Check both transformed corners in physical window pixels.
		var screen_rect := root.get_final_transform() * Rect2(dialog.position,dialog.size)
		print("Physical ",root.size," logical ",root.get_visible_rect()," court ",screen_rect)
		check(Rect2(Vector2.ZERO,Vector2(root.size)).grow(1).encloses(screen_rect),"Mandate fits "+str(bounds))
		await shot("fit_%d.png" % bounds.x)
		check((court.stage.size*court.stage.scale-Vector2(dialog.size)).length()<2.,"Entire design canvas scales with window")
	root.size=Vector2i(1400,900);root.content_scale_size=root.size;await frames();dialog.queue_free();await frames()
	print("Council ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
