extends SceneTree
# Run with --script res://tools/regression_japan_event_panel.gd -- --smoke [--qa-output=ABS]
const Events = preload("res://ui/japan_event_panel.gd")
class Sample extends Control:
	var answers: Array[int] = []
	var cancellations := 0
	func _event_answer(index: int) -> void:
		answers.append(index)

var host := Sample.new()
var checks := 0
var failures := 0
var output := ""
var events := {}
var dialog: AcceptDialog

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output = arg.trim_prefix("--qa-output=")
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		printerr("FAIL ",label)
		failures += 1

func sample(id: String) -> Dictionary:
	var event: Dictionary = events[id]
	var choices: Array = event.options.duplicate(true)
	for option: Dictionary in choices:
		option.label = option.label_en
		option.enabled = true
		for effect: Dictionary in option.effects:
			if effect.kind == "gold_months": effect.text_en = "%+d gold" % int(effect.value*40)
	return {"type":"jp_choice","category":event.category,"title":event.title_en,"chain":event.chain_id if event.chain_id else "",
		"heading":"Historical Turning Points" if event.category=="historical" else "Faith and Religion",
		"place":"Kyoto","description":event.description_en,"options":choices}

func node(key: String) -> Control:
	return dialog.find_child(key,true,false)

func show_item(item: Dictionary, name: String) -> void:
	if is_instance_valid(dialog):
		dialog.hide()
		dialog.queue_free()
	dialog = AcceptDialog.new()
	host.add_child(dialog)
	dialog.canceled.connect(func(): host.cancellations+=1)
	Events.populate(host,dialog,item)
	for i in 12: await process_frame
	check(dialog.visible and not dialog.get_ok_button().visible,"no automatic OK")
	check(dialog.size.x<root.content_scale_size.x and dialog.size.y<root.content_scale_size.y,"window fits")
	var art := node("EventArt") as TextureRect
	check(art.texture is AtlasTexture and art.texture.region.size.x==(437 if item.get("chain","") else 506),"atlas")
	check(node("Story").size.x>120 and node("EventTitle").size.x>120,"wrap room")
	check((node("EventScroll") as ScrollContainer).get_h_scroll_bar().visible==false,"no horizontal scrolling")
	print(name,"  ",dialog.size," scroll ",node("EventScroll").size," body ",node("EventLayout").size)
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(dialog.get_texture().get_image().save_png(output.path_join(name+".png"))==OK,"saved image")

func click(target: Button) -> void:
	var position := target.get_global_rect().get_center() + Vector2(dialog.position)
	var motion := InputEventMouseMotion.new()
	motion.position = position
	motion.global_position = position
	motion.relative = Vector2(1,0)
	root.push_input(motion,true)
	await process_frame
	check(dialog.gui_get_hovered_control()==target,"text passes pointer to "+target.name)
	for down in [true,false]:
		var event := InputEventMouseButton.new()
		event.button_index = MOUSE_BUTTON_LEFT
		event.position = position
		event.global_position = position
		event.button_mask = MOUSE_BUTTON_MASK_LEFT if down else 0
		event.pressed = down
		root.push_input(event,true)
		await process_frame

func run() -> void:
	root.gui_embed_subwindows = true
	if DisplayServer.get_name()=="headless": root.notify_mouse_entered()
	root.content_scale_size = Vector2i(1280,720)
	root.size=root.content_scale_size
	root.add_child(host)
	host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	var catalog: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/events/japan_events_1400_1600.json"))
	for entry: Dictionary in catalog.events: events[entry.id]=entry
	await show_item(sample("JP_EVT_HIS_001"),"shogun")
	check(host.answers.is_empty(),"no default order")
	var a := node("Choice0") as Button
	check("-80 gold" in a.accessibility_description and "6 months" in a.accessibility_description,"actual gold and follow-up")
	check(a.size.x>280 and a.size.y>80,"choice target")
	await click(a)
	check(host.answers==[0],"click through card content")
	var item := sample("JP_EVT_REL_003")
	item.options[0].enabled = false
	item.options[0].reason = "You need another 36 gold."
	await show_item(item,"odds")
	check(node("Choice0").disabled and "36 gold" in node("Choice0").accessibility_description,"disabled with reason")
	var right := node("Choice1") as Button
	check("%" in right.accessibility_description and item.options[1].random_outcomes[0].text_en in right.accessibility_description,"roll and consequence")
	await click(node("Choice0"))
	check(host.answers==[0],"disabled decision cannot be clicked")
	await click(right)
	check(host.answers.back()==1,"second decision")
	await click(node("Postpone"))
	check(host.cancellations==1 and host.answers.size()==2,"X postpones")
	var result := sample("JP_EVT_HIS_001")
	result.type = "jp_outcome"
	result.erase("options")
	result.description = "The talks succeeded. The provincial lords have returned to court.\n\n+2 stability  ·  −80 gold"
	await show_item(result,"result")
	check(node("Understood")!=null and node("Choice0")==null,"outcome")
	await click(node("Understood"))
	check(host.answers.back()==-1,"acknowledge")
	root.content_scale_size = Vector2i(720,540)
	root.size = root.content_scale_size
	item.options.append_array(item.options.duplicate(true))
	item.description = (item.description+" ").repeat(4)
	await show_item(item,"narrow")
	check((node("EventScroll") as ScrollContainer).get_v_scroll_bar().visible,"long text scrolls")
	node("Choice3").grab_focus()
	for i in 4: await process_frame
	check((node("EventScroll") as ScrollContainer).scroll_vertical>0,"focus scrolls to last choice")
	var escape := InputEventKey.new()
	escape.keycode = KEY_ESCAPE
	escape.pressed = true
	root.push_input(escape,true)
	await process_frame

	check(host.cancellations==2 and host.answers.size()==3,"escape postpones")
	print("Japan event panel ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
