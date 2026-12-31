extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
var output: String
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
	if "--smoke" not in OS.get_cmdline_user_args():quit(2);return
	create_timer(100).timeout.connect(func():quit(3))
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await frames(25)
	var entry: Dictionary={}
	for item: Dictionary in app.scenarios:
		if item.id=="japan_1400":entry=item
	check(app.start_campaign(entry,"JMNG"),"Current expanded campaign starts")
	if failures:quit(1);return
	app._pause_clock();app._resume_after_event=false
	for i in 30:
		await process_frame
		if app.state.get("events",[]).is_empty():break
		if is_instance_valid(app.event_dialog):
			var kind: String=app.state.events[0].get("type","")
			app._event_answer(0 if kind in ["choice","jp_choice","ai_diplomacy"] else -1)
	app._pause_clock();await frames()

	var market: Dictionary=Native.invoke("finance",{"compact":true}).market
	var chosen: Dictionary={}
	var hub: String=""
	for home: Dictionary in app._owned_market_options(market):
		var route_list: Array=app._trade_destinations(market, home.id)
		for row: Dictionary in route_list:
			if not row.has("historic_freight_pct") or row.get("blocked",false):continue
			if not row.get("candidate_available",false) or not row.get("merchant_available",true):continue
			if chosen.is_empty() or (not chosen.get("historic_sea",false) and row.get("historic_sea",false)):
				chosen=row
				hub=home.id
	check(not chosen.is_empty(),"Ming has an available historical route")
	if chosen.is_empty():quit(1);return
	var dest: String=chosen.id
	print("Offer ",hub," to ",dest," ",chosen.historic_name)
	app._open_trade_routes(hub,dest)
	await frames(12)
	var page: Control=app._trade_routes_menu
	check(page._selected==dest,"Correct market destination")
	var tip: String=page._row_buttons[dest].tooltip_text
	print(tip)
	check(tip.contains(chosen.historic_name) and tip.contains("Freight"),"Live UI shows the bonus included in the quote")
	if chosen.has("historic_ports"):check(tip.contains(chosen.historic_ports),"Both physical ports match")
	check(not page._activate.disabled,"Can commission the historical route")
	if failures:quit(1);return
	page._activate.pressed.emit()
	await frames(12)
	var policy: Dictionary=Native.invoke("finance",{"compact":true}).market.policies[hub]
	check(policy.manual and float(policy.shares.get(dest,0))==100.0,"Route was commissioned")
	check(int(app._merchant_summary().routes)==1,"One merchant in service")
	await shot("market.png")
	page._stop.pressed.emit()
	await frames(12)
	policy=Native.invoke("finance",{"compact":true}).market.policies[hub]
	check(policy.manual and policy.shares.is_empty(),"Manual suspension clears the order")
	check(int(app._merchant_summary().routes)==0,"Merchant returned")
	page._automatic.pressed.emit()
	await frames(12)
	policy=Native.invoke("finance",{"compact":true}).market.policies[hub]
	check(not policy.manual,"Automatic route selection restored")
	app._close_economy_window()
	print("Market ",checks," checks, ",failures," failures")
	quit(1 if failures>0 else 0)
