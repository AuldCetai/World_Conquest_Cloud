extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String)->void:
	checks+=1
	if not ok: failures+=1;push_error("FAIL "+label)
	else:print("PASS "+label)
func frames(n: int=8)->void:
	for i in n:await process_frame
func shot(file: String)->void:
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/"+file)
func _initialize()->void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1400,900);root.content_scale_size=root.size
	run.call_deferred()
func run()->void:
	check(Native.invoke("ping").get("port_revision")==290,"Updated production native revision290")
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JM01"),"Current expanded campaign starts")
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
	check(court.find_child("MandateReform7",true,false).disabled,"Tributary cannot enact Emperor reforms")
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
	await shot("v290_mandate_after.png")
	for bounds: Vector2i in [Vector2i(1024,768),Vector2i(1920,1080)]:
		root.size=bounds;root.content_scale_size=bounds;await frames(12);court.fit_window();await frames()
		check(dialog.size.x<=root.size.x and dialog.size.y<=root.size.y,"Mandate fits "+str(bounds))
		check((court.stage.size*court.stage.scale-Vector2(dialog.size)).length()<2.,"Entire design canvas scales with window")
	root.size=Vector2i(1400,900);root.content_scale_size=root.size;await frames();dialog.queue_free();await frames()
	var event:=AcceptDialog.new();app.add_child(event)
	preload("res://ui/japan_event_panel.gd").populate(app,event,{"type":"jp_choice","heading":"World Event","title":"A Changing World","description":"Envoys bring news from distant courts. New alliances will reshape the balance of power.","category":"historical","options":[{"label":"Receive the envoys","enabled":true,"effects":[{"text_en":"Relations improve."}]}]})
	await frames(15)
	var ornament=event.get_node("EventOrnament")
	var frame: NinePatchRect=ornament.surface.get_node("WorldEventPainting")
	check(frame.texture!=null and not frame.draw_center,"Separate painted world-event border keeps center clear")
	check(frame.mouse_filter==Control.MOUSE_FILTER_IGNORE,"Decorative frame cannot intercept event choices")
	check(event.find_child("Choice0",true,false)!=null,"Event decisions remain interactive")
	await shot("v290_world_event_after.png");event.queue_free();await frames()
	# The sidebar component itself is exercised with the real app/native quote.
	var actions:=HBoxContainer.new();app.add_child(actions)
	var service=preload("res://ui/peasant_service.gd").new();app.add_child(service);service.configure(app,actions);await frames()
	check(actions.get_child_count()==1 and actions.get_child(0).name=="ImpressPeasants","Only Impress icon remains, core call removed")
	check("-10%" in service.button.tooltip_text and "25 opinion" in service.button.tooltip_text,"Impress tooltip explains new production and diplomatic consequences")
	print("v290 GUI: ",checks," checks; ",failures," failures")
	quit(1 if failures else 0)
