extends SceneTree
## Deterministic UI contract regression. Optional --native runs the real Main scene.
const Trade = preload("res://ui/trade_routes_menu.gd")
const Finance = preload("res://ui/finance_menu.gd")
const View = preload("res://ui/trade_route_view.gd")
var checks := 0
var failures: Array[String] = []
var report_dir := "user://trade-ui-qa"

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--report-dir="): report_dir = argument.trim_prefix("--report-dir=")
	DirAccess.make_dir_recursive_absolute(report_dir)
	call_deferred("verify")

func check(value: bool, message: String) -> void:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL: ", message)

func settle(frames: int = 4) -> void:
	for index in frames: await process_frame

func click(control: Control) -> void:
	var window := control.get_window()
	var pos := control.get_global_rect().get_center()
	if window != root and window.is_embedded(): pos += Vector2(window.position)
	var motion := InputEventMouseMotion.new()
	motion.position = pos
	motion.global_position = pos
	motion.relative = Vector2.ONE
	root.push_input(motion, true)
	# Let Godot close a hover tooltip before the following physical click.
	await settle(2)
	for pressed: bool in [true, false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.pressed = pressed
		event.position = pos
		event.global_position = pos
		root.push_input(event, true)
	await settle(8)

func row(id: String, profit: float, active: bool = false, available: bool = true) -> Dictionary:
	return {"id":id,"name":id.capitalize(),"share":100.0 if active else 0.0,"active":active,"merchant_limited":false,"candidate_available":true,"forecast_profit":profit*4.0,"forecast_income":100.0,"forecast_cost":50.0,"forecast_player_profit":profit,"forecast_player_road_bonus_income":1.25,"road_bonus_percent":3.0,"road_paved_fraction":0.5,"road_available":true,"road_total_length":20.0,"road_paved_length":10.0,"forecast_requires_merchant":true,"merchant_available":available}

func verify() -> void:
	root.size = Vector2i(1280, 900)
	var trade := Trade.new()
	root.add_child(trade)
	trade.position = Vector2(30, 30)
	trade.size = Vector2(1000, 780)
	var merchants := {"max":2,"available":0,"routes":1,"tasks":1,"population":170000,"next_population":300000}
	var markets: Array[Dictionary] = [{"id":"a","name":"Kyoto"},{"id":"b","name":"Osaka"}]
	var context := {"source":"a","markets":markets,"merchant":merchants}
	var rows: Array[Dictionary] = [row("alpha",5.0,true),row("beta",25.0),row("gamma",-3.0,false,false)]
	trade.setup("Kyoto",rows,true,context)
	await settle()
	check(trade._picker.item_count == 2,"all editable source centres listed")
	check(trade._selected == "alpha","current route initially selected")
	check(trade._pool.text.contains("2 / 2") and trade._pool.text.contains("0 free"),"shared pool includes tasks and routes")
	check(trade._pool.tooltip_text.contains("Population grants no extra merchants") and not trade._pool.tooltip_text.contains("300000"),"Merchant slots use the Agent Corps rules")
	var voyage := row("malacca",10.0)
	voyage.merge({"historic_name":"Strait passage","historic_status":"Open","historic_ports":"Port A to Port B","historic_freight_pct":8.0,"historic_risk_pct":3.0})
	var voyage_tip: String=View.potential_tooltip(voyage)
	check(voyage_tip.contains("Strait passage") and voyage_tip.contains("Port A to Port B") and voyage_tip.contains("8%") and voyage_tip.contains("3.0%"),"Voyage includes ports and discounts in its forecast")
	var inactive_tip: String = trade._row_buttons.beta.tooltip_text
	check(inactive_tip.contains("+25.00") and inactive_tip.contains("+100.00"),"inactive hover distinguishes player share from node profit")
	check(inactive_tip.contains("3.00%") and inactive_tip.contains("10.00 / 20.00"),"inactive hover includes live paved-road bonus and extent")
	check(inactive_tip.contains("100%") and inactive_tip.contains("other sources stay unchanged"),"counterfactual scope explained")
	var requests: Array[Dictionary] = []
	trade.manual_requested.connect(func(shares: Dictionary): requests.append(shares))
	trade.focus_destination("beta")
	check(not trade._activate.disabled,"native forecast credits released source slot for a switch")
	trade._activate.pressed.emit()
	check(requests.size() == 1 and requests[0] == {"beta":100.0},"single-destination switch emits exact ID and100%")
	trade.show_result("Capacity changed",false)
	trade.focus_destination("gamma")
	check(trade._activate.disabled,"native no-slot candidate cannot activate")
	rows[2]["blocked"] = true
	rows[2]["merchant_available"] = true
	trade.refresh_market(rows,true,context)
	trade.focus_destination("gamma")
	check(trade._activate.disabled and trade._activate.tooltip_text.contains("Blocked"),"blocked candidate cannot activate and explains traffic restriction")
	trade.focus_destination("beta")
	trade._split.button_pressed = true
	await settle()
	var field: LineEdit = trade._editors.beta.get_line_edit()
	field.text = "25,5%"
	field.text_changed.emit(field.text)
	trade._sort_by("profit")
	check(is_equal_approx(float(trade._shares.beta),25.5),"sorting commits typed decimal-comma draft before rebuild")
	check(trade._selected == "beta","sorting preserves selected destination")
	rows[1]["forecast_player_profit"] = 31.0
	trade.refresh_market(rows,true,context)
	check(is_equal_approx(float(trade._shares.beta),25.5),"live daily refresh keeps unsaved shares")
	check(trade._row_buttons.beta.tooltip_text.contains("+31.00"),"live refresh replaces inactive tooltip forecasts")
	check(trade._rows[1].forecast_player_profit == 31.0,"numeric forecast remains separate from formatted text")
	trade.setup("Osaka",rows,false,{"source":"b","markets":markets,"merchant":merchants})
	trade.setup("Kyoto",rows,true,context)
	check(is_equal_approx(float(trade._shares.beta),25.5),"switching source and back restores source-specific draft")
	trade._stop.disabled = false
	trade._stop.pressed.emit()
	check(requests.back().is_empty(),"stop exports emits empty manual policy")
	trade.show_result("Stopped",true)
	var automatic := [0]
	trade.automatic_requested.connect(func(): automatic[0] += 1)
	trade._automatic.pressed.emit()
	check(automatic[0] == 1,"automatic mode emits its own request")
	trade.show_result("Automatic",true)
	trade.accept_policy()
	trade.refresh_market(rows,false,context)
	check(trade._shares == trade._saved_shares,"successful policy write clears submitted draft")
	trade._shares = {"alpha":70.0,"beta":40.0,"gamma":0.0}
	var before := requests.size()
	trade._apply_manual_shares()
	check(requests.size() == before and trade._status.text.contains("100%"),"over-allocation rejected locally without native request")
	trade.setup("Kyoto",rows,false,{"source":"a","markets":[],"merchant":merchants})
	check(trade._picker.disabled and trade._activate.disabled and trade._automatic.disabled,"lost source ownership disables route writes")
	var negative := row("negative",0.0)
	negative["forecast_player_profit_exact"] = -0.002
	var positive := row("positive",0.0)
	positive["forecast_player_profit_exact"] = 0.001
	var zero := row("zero",0.0)
	zero["forecast_player_profit_exact"] = 0.0
	var tiny: Array[Dictionary] = [negative,zero,positive]
	trade.setup("Kyoto",tiny,false,context)
	trade._sort_key = "name"
	trade._sort_by("profit")
	check(trade._row_before(positive,zero) and trade._row_before(zero,negative),"profit sort uses exact values below display rounding")
	var loss_label: Label = trade._list.get_node("Route_negative").find_child("ProfitValue",true,false)
	var zero_label: Label = trade._list.get_node("Route_zero").find_child("ProfitValue",true,false)
	var gain_label: Label = trade._list.get_node("Route_positive").find_child("ProfitValue",true,false)
	check(loss_label.text.contains("−<0.01") and loss_label.get_theme_color("font_color") == Trade.Style.NEGATIVE,"sub-cent loss is visible and red")
	check(gain_label.text.contains("+<0.01") and gain_label.get_theme_color("font_color") == Trade.Style.POSITIVE,"sub-cent gain is visible and green")
	check(zero_label.text == "0.00 / mo" and zero_label.get_theme_color("font_color") == Trade.Style.INK,"true zero is neutral without positive sign")
	trade.focus_destination("negative")
	check(trade._detail.text.contains("−<0.01") and trade._detail.text.contains(Trade.Style.NEGATIVE.to_html(false)),"selected detail keeps exact loss sign and colour")
	check(View.potential_tooltip(negative).contains("−<0.01"),"hover text retains a sub-cent loss")
	var custom_tip := View.potential_control(negative)
	var loss_tinted := false
	for line: Label in custom_tip.get_child(0).get_children():
		if line.text.begins_with("Your expected share:"):
			loss_tinted = line.get_theme_color("font_color") == Trade.Style.NEGATIVE
	check(loss_tinted,"custom hover tooltip colours exact loss")
	custom_tip.free()
	trade.queue_free()
	await settle()
	var finance := Finance.new()
	root.add_child(finance)
	finance.size = Vector2(1100,850)
	var actual: Array[Dictionary] = [{"id":"a>beta","name":"Kyoto → Beta","source":"a","target":"beta","export":50.0,"profit":100.0,"player_profit":25.0,"active":true,"road_available":true,"road_bonus_percent":3.0}]
	finance.setup({"income":100.0,"upkeep":40.0},{},actual,markets,"a",merchants)
	await settle()
	var slider: HSlider = finance._sliders.taxation
	slider.value = 63
	finance._debounce.stop()
	var slider_id := slider.get_instance_id()
	actual[0]["player_profit"] = 28.0
	finance.update_routes(actual,markets,merchants)
	check(finance._sliders.taxation.get_instance_id() == slider_id and slider.value == 63,"ledger refresh preserves live budget control and draft")
	check(finance._tree.get_root().get_first_child().get_text(2) == "+28.00","Finance shows player share instead of total node profit")
	check(finance._tree.get_root().get_first_child().get_tooltip_text(2).contains("+100.00"),"Finance tooltip separately explains node total")
	finance.update_routes(actual,[],merchants)
	check(finance._edit_button.disabled and finance._rights_label.text.contains("legal owner"),"no-source ownership reason visible")
	finance.queue_free()
	await settle()
	if "--native" in OS.get_cmdline_user_args(): await native_verify()
	var report := {"checks":checks,"passed":checks-failures.size(),"failures":failures}
	FileAccess.open(report_dir.path_join("trade-ui-qa.json"),FileAccess.WRITE).store_string(JSON.stringify(report,"\t"))
	print("TRADE_UI_QA ",JSON.stringify(report))
	quit(0 if failures.is_empty() else 1)

func native_verify() -> void:
	var Native = load("res://ui/native_campaign.gd")
	var app = load("res://ui/Main.tscn").instantiate()
	root.add_child(app)
	await settle(12)
	app._show_setup()
	await settle()
	for index in app.scenario_menu.item_count:
		if app.scenario_menu.get_item_metadata(index).id == "japan_1400":
			app.scenario_menu.select(index)
			app._setup_map_selected(index)
			break
	app._choose_setup_tag("JASH")
	await app._start_from_setup()
	await settle(12)
	for index in 16:
		if app.state.events.is_empty(): break
		# --smoke intentionally suppresses modal creation; acknowledge the real event.
		app._render_state(Native.invoke("event",{"option":0}))
		await settle()
	check(app.state.events.is_empty(),"native fixture clears initial events before advancing")
	var result: Dictionary = Native.invoke("finance",{"compact":true})
	check(result.get("ok",false) and not result.get("market",{}).get("candidates",{}).is_empty(),"real Native provides live destination candidates")
	if not result.market.get("candidates",{}).is_empty():
		var candidate: Dictionary = result.market.candidates.values().front()
		check(candidate.has("forecast_player_profit_exact") and candidate.has("forecast_player_road_bonus_income_exact"),"real Native provides exact candidate values for tiny profit signs")
	if not result.market.get("forecast",{}).get("routes",{}).is_empty():
		var actual: Dictionary = result.market.forecast.routes.values().front()
		check(actual.has("player_profit_exact") and actual.has("player_road_bonus_income_exact"),"real Native provides exact current player share")
	var markets: Array[Dictionary] = app._owned_market_options(result.market)
	check(not markets.is_empty(),"real JASH owns an editable source centre")
	if markets.is_empty(): return
	app._open_trade_routes(str(markets.front().id))
	await settle(10)
	var page: Control = app._trade_routes_menu
	check(page._picker.item_count == markets.size(),"Main passes all owned source centres")
	var inactive := ""
	for record: Dictionary in page._rows:
		if not record.get("active",false) and record.has("forecast_player_profit"):
			inactive = str(record.id)
			break
	check(not inactive.is_empty(),"real inactive destination has a player forecast")
	if not inactive.is_empty():
		page.focus_destination(inactive)
		await settle(6)
		var button: Button = page._row_buttons[inactive]
		page._scroll.ensure_control_visible(button)
		await settle(5)
		var local_pos := button.get_global_rect().get_center()
		var pos := local_pos + Vector2(app._economy_window.position)
		Input.warp_mouse(pos)
		var motion := InputEventMouseMotion.new()
		motion.position = local_pos
		motion.global_position = pos
		motion.relative = Vector2(1, 0)
		app._economy_window.grab_focus()
		if app._economy_window.has_method("notify_mouse_entered"): app._economy_window.notify_mouse_entered()
		app._economy_window.push_input(motion, true)
		var root_motion := motion.duplicate() as InputEventMouseMotion
		root_motion.position = pos
		root.push_input(root_motion, true)
		await create_timer(1.2).timeout
		check(app._economy_window.gui_get_hovered_control() == button,"native embedded window receives actual hover on inactive destination")
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(report_dir.path_join("trade-inactive-tooltip.png"))
		check(button.tooltip_text.contains("Your expected share") and button.tooltip_text.contains("Paved-road bonus"),"real inactive tooltip includes player profit and road bonus")
		# Drive the same real controls a player uses; no alternate policy writer.
		await click(page._activate)
		var policy: Dictionary = Native.invoke("finance",{"compact":true}).market.policies[app._selected_market]
		check(policy.manual and float(policy.shares.get(inactive,0)) == 100.0,"real Activate/Switch saves selected destination immediately")
		check(page._rows.any(func(record: Dictionary): return str(record.id) == inactive and record.get("active",false)),"real active state refreshes after switch")
		await click(page._stop)
		policy = Native.invoke("finance",{"compact":true}).market.policies[app._selected_market]
		check(policy.manual and policy.shares.is_empty(),"real Stop clears source exports")
		var stopped: Dictionary = app._merchant_summary()
		check(int(stopped.routes) == 0,"real Stop releases the source route's merchant")
		await click(page._automatic)
		policy = Native.invoke("finance",{"compact":true}).market.policies[app._selected_market]
		check(not policy.manual,"real Automatic restores native selection")
		page._split.button_pressed = true
		await settle()
		var typed: LineEdit = page._editors[inactive].get_line_edit()
		typed.text = "12.5%"
		typed.text_changed.emit(typed.text)
		var day_before: String = JSON.stringify(app.state.date)
		var next: Dictionary = Native.invoke("advance",{"days":1})
		app._render_state(next)
		await settle(10)
		check(JSON.stringify(app.state.date) != day_before,"native fixture advances a real simulation day")
		check(is_equal_approx(float(page._shares[inactive]),12.5),"open editor daily refresh preserves a typed unsaved split")
		check(app._economy_refresh_date == JSON.stringify(app.state.date),"Main refreshes open finance data on day change")
	app._close_economy_window()
	app._open_finance()
	await settle(12)
	var finance_page: Control = app._finance_menu
	if is_instance_valid(finance_page):
		var ancestor: Node = finance_page.get_parent()
		while ancestor != null and not ancestor is ScrollContainer: ancestor = ancestor.get_parent()
		if ancestor is ScrollContainer:
			ancestor.scroll_vertical += int(finance_page._merchant_label.get_global_position().y - ancestor.get_global_position().y) - 25
		await settle(8)
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(report_dir.path_join("finance.png"))
	check(app.agent_buttons.merchant.tooltip_text.contains("Shared merchant pool"),"main merchant button uses shared-pool tooltip")
	app.queue_free()
	await settle(4)
