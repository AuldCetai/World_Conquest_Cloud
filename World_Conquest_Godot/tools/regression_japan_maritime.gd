extends SceneTree
# --script res://tools/regression_japan_maritime.gd -- --smoke [--qa-output=ABS]
const Maritime = preload("res://ui/maritime_panel.gd")
const Ink = preload("res://ui/title_style.gd")
const PopupLayout = preload("res://ui/popup_layout.gd")

class Sample extends Control:
	var state := {"day":32}
	func _button(parent: Control, title: String, callback: Callable) -> Button:
		var b := Button.new()
		b.text = title
		b.pressed.connect(callback)
		parent.add_child(b)
		return b

var host := Sample.new()
var panel := Maritime.new()
var dialog := AcceptDialog.new()
var output := ""
var checks := 0
var failures := 0

func _initialize() -> void:
	if not "--smoke" in OS.get_cmdline_user_args():
		quit(2)
		return
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): output=arg.trim_prefix("--qa-output=")
	if not output.is_empty(): DirAccess.make_dir_recursive_absolute(output)
	run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks+=1
	if not ok:
		printerr("FAIL ",label)
		failures+=1

func sample() -> Dictionary:
	return {
		"ok":true,"treasury":321.56,"limit":3,"trade_limit":18,"dues":0.20,"trade_pp":10,
		"upkeep":0.30,"hire_cost":50,"hire_block":"",
		"admirals":{"m1":{"id":"m1","base":"a","name":"Kagawa Harunaga","age":42,
			"roles":["admiral"],"skills":{"military":4,"diplomatic":6,"administrative":3}}},
		"posts":{"a":{"person":"m1","mission":"escort"}},
		"ports":{
			"a":{"name":"Sakai","level":2,"unrest":12,"fishery":3,"blocked":"",
				"build":{"cost":121.,"days":60,"ok":true},
				"quotes":{"m1":{
					"patrol":{"dues":.57,"upkeep":.45,"unrest":2.7,"trade_pp":0,"cost":8.,"reason":""},
					"escort":{"dues":.20,"upkeep":.30,"unrest":0.,"trade_pp":10,"cost":10.,"reason":"Already on this duty."},
					"fishing":{"dues":1.42,"upkeep":.18,"unrest":0.,"trade_pp":0,"cost":6.,"reason":""}}}},
			"b":{"name":"Hakata","level":0,"unrest":5,"fishery":0,"blocked":"Complete a Harbor here before issuing orders.",
				"build":{"cost":110.,"days":60,"ok":true},"quotes":{}}
		}
	}

func settle(label: String) -> void:
	for i in 12: await process_frame
	var scroll := dialog.get_node("PopupContent") as ScrollContainer
	print(label," size ",dialog.size," body ",panel.size)
	check(dialog.size.x<=root.size.x && dialog.size.y<=root.size.y,"dialog fits viewport")
	check(not scroll.get_h_scroll_bar().visible,"no horizontal scrollbar")
	if output.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	check(dialog.get_texture().get_image().save_png(output.path_join(label+".png"))==OK,"saved image")

func run() -> void:
	root.gui_embed_subwindows = true
	root.content_scale_size = Vector2i(1280,720)
	root.size=root.content_scale_size
	root.add_child(host)
	host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	host.add_child(dialog)
	dialog.title="Maritime Command"
	dialog.exclusive=false
	dialog.ok_button_text="Close"
	dialog.theme=Ink.make()
	dialog.theme.default_font_size=15
	dialog.theme.set_stylebox("panel","AcceptDialog",Ink.plate("#0d1d19","#ca9e55",2,12))
	var body := VBoxContainer.new()
	PopupLayout.attach(dialog,body)
	body.add_child(panel)
	panel.configure(host,sample())
	PopupLayout.show_body(body)
	await settle("duties")
	check(panel.portrait.visible and panel.portrait.texture is AtlasTexture,"admiral portrait")
	for i in 4:
		var art := panel.find_child("MaritimeArt"+str(i),true,false) as TextureRect
		check(art.texture is AtlasTexture and art.texture.region.size.x==760,"maritime art tile "+str(i))
	check(panel.officer_id=="m1" and panel.port_id=="a","port selection")
	check(panel.cards.escort.command.disabled and panel.cards.escort.command.text=="On duty","assigned duty locked")
	check(not panel.cards.patrol.command.disabled and "8.00" in panel.cards.patrol.command.text,"switch price visible")
	check("1.42" in panel.cards.fishing.effect.text,"port sales preview")
	check(not panel.recall.disabled and "Kagawa" in panel.recall.tooltip_text,"recall tooltip")
	panel.ports.select(1)
	panel.ports.item_selected.emit(1)
	check(panel.port_id=="b" and panel.cards.fishing.command.disabled,"no crew orders until built")
	check(not panel.build.disabled and "110.00" in panel.build.text and "60" in panel.build.tooltip_text,"build Harbor price and days")
	var locked := sample()
	locked.posts.clear()
	locked.admirals.clear()
	locked.ports.erase("a")
	locked.hire_block="Build a Harbor in a coastal province you control first."
	locked.dues=0
	locked.upkeep=0
	locked.trade_pp=0
	panel.display(locked)
	await settle("coast")
	check(panel.hire.disabled and panel.recall.disabled and "Harbor" in panel.hint.text,"before first port")
	locked.ports.clear()
	panel.display(locked)
	await settle("inland")
	check(panel.build.disabled and panel.ports.disabled and "coastal" in panel.hint.text,"inland guidance")
	print("Maritime panel ",checks," checks, ",failures," failures")
	quit(1 if failures else 0)
