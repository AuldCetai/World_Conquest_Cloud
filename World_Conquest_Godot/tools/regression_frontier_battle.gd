extends SceneTree
## Standalone presentation fixture. Does not load or advance a campaign.
## Run with --script res://tools/regression_frontier_battle.gd
## Optional -- --qa-output=<absolute path> for snapshots with a display.
const LivePanel = preload("res://ui/battle_panel.gd")
const Style = preload("res://ui/campaign_style.gd")
const Screen := Vector2i(1260,820)
var failures := 0
var folder := ""

class Host extends Control:
	var state := {"day":4,"player_tag":"JASH","countries":{},"military":{"unit_roster":[
		{"id":"infantry","group":"infantry","code":"ASH","name":"Ashigaru"},
		{"id":"cavalry","group":"cavalry","code":"CAV","name":"Mounted samurai"},
		{"id":"artillery","group":"artillery","code":"ART","name":"Field artillery"}]}}
	var map_catalog := {"countries":{"JASH":{"short_name":"Ashikaga","flag_texture":"res://Assets/flags/countries/JASH.png"},
		"JHOS":{"short_name":"Hosokawa","flag_texture":"res://Assets/flags/countries/JHOS.png"}},"provinces":{"fixture":{"terrain":"Plains"}}}
	var textures := {}
	func _label(parent: Control,title: String="") -> Label:
		var label := Label.new()
		label.text=title
		parent.add_child(label)
		return label
	func _button(parent: Control,title: String,cb: Callable) -> Button:
		var button := Button.new()
		button.text=title
		button.pressed.connect(cb)
		parent.add_child(button)
		return button
	func _texture(path: String) -> Texture2D:
		if not textures.has(path):
			var image := Image.load_from_file(ProjectSettings.globalize_path(path))
			if not image or image.is_empty(): return null
			image.generate_mipmaps()
			textures[path]=ImageTexture.create_from_image(image)
		return textures[path]

func _fixture() -> Dictionary:
	var units := {}
	var dice := []
	var daily := {}
	var sides := []
	for i in 2:
		var tag := "JASH" if i==0 else "JHOS"
		var side := {"tags":[tag],"general_name":"Yoshimitsu" if i==0 else "Mitsumoto","stratagem":"bombard" if i==0 else "hold",
			"skills":{"fire":3-i,"shock":2+i,"maneuver":2},"die":7 if i==0 else 4,"supported":3,"losses_today":46 if i==0 else 81,
			"men":2079 if i==0 else 1924,"morale":.784 if i==0 else .623,"morale_change":-.058 if i==0 else -.098,
			"front":[],"back":[],"reserve":[],"retreated":[]}
		for row: String in ["front","back"]:
			for j in 9:
				if row=="back" and j not in [3,4,5]:
					side[row].append(null)
					continue
				var id := "%d_%s_%d"%[i,row,j]
				var type := "artillery" if row=="back" else "cavalry" if j in [0,8] else "infantry"
				side[row].append(id)
				units[id]={"unit":type,"men":197-((j*7+11*i)%30),"morale":.92-.04*((i*3+j)%7)-.16*i,"army":"Army %d"%(i+1),"owner":tag}
				if row=="front":
					daily[id]={"men":[2,6,9,3,7,5,7,4,3][j] if i==0 else [5,8,7,14,13,9,6,11,8][j],"morale":.025+.022*i+.007*((j+3)%6)}
				dice.append({"unit":id,"target":"%d_front_%d"%[1-i,j if row=="front" else j-1],"die":side.die,"rear":row=="back","inflicted":4+i})
		sides.append(side)
	var history := []
	for i in 3:
		history.append({"round":"Fire","phase_day":i+1,"side_dice":[7,4],"dice":dice,
			"side_summaries":[{"men":2079+46*(2-i),"losses":46,"morale_change":-.058},{"men":1924+81*(2-i),"losses":81,"morale_change":-.098}]})
	return {"ok":true,"units":units,"battle":{"status":"active","combat_mode":"japan_phases","province":"fixture","phase":"Fire","phase_day":3,"combat_days":3,"phase_length":3,"sides":sides,"history":history,"daily_damage":daily,"defender_side":0,"defender_reduction":.05}}

func _initialize() -> void:
	for arg in OS.get_cmdline_user_args():
		if arg.begins_with("--qa-output="): folder=arg.trim_prefix("--qa-output=")
	create_timer(15.).timeout.connect(func(): printerr("Battle QA timeout"); quit(1))
	run.call_deferred()

func check(ok: bool, what: String) -> void:
	if not ok:
		failures+=1
		printerr("FAIL ",what)

func capture(layer: Control,name: String,at: float) -> void:
	layer.set_process(false)
	layer._clock=at
	layer.queue_redraw()
	for i in 3: await process_frame
	if folder.is_empty() or DisplayServer.get_name()=="headless": return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	check(image!=null and image.save_png(folder.path_join(name+".png"))==OK,"Save "+name)

func run() -> void:
	root.content_scale_size=Screen
	root.size=Screen
	var host := Host.new()
	root.add_child(host)
	host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	host.theme=Style.parchment_theme()
	var shell := PanelContainer.new()
	shell.position=Vector2(45.,30.)
	shell.custom_minimum_size=Vector2(1170,0)
	host.add_child(shell)
	var box := VBoxContainer.new()
	shell.add_child(box)
	var title := host._label(box,"Battle of Kyoto")
	title.horizontal_alignment=HORIZONTAL_ALIGNMENT_CENTER
	title.add_theme_font_size_override("font_size",24)
	var panel := LivePanel.new()
	box.add_child(panel)
	var report := _fixture()
	var original := report.duplicate(true)
	panel.configure(host,"fixture",report)
	for i in 3: await process_frame
	var board: Control = panel.board
	var field: Control = board.engagement
	check(field.visible and field._moves.size()==24,"Full participant replay")
	check(field._home==0 and field._hits.size()==18,"Damage and tags")
	check(panel.damage_log.visible,"Damage log")
	await capture(field,"battle-fire",.54)
	check(report==original,"Renderer did not change data")
	panel._apply(report)
	check(is_equal_approx(field._clock,.54),"Identical reports preserve replay position")
	report.battle.combat_days=4
	report.battle.phase="Shock"
	report.battle.phase_day=1
	report.battle.history[-1].round="Shock"
	report.battle.history[-1].phase_day=1
	host.state.player_tag="JHOS"
	panel._apply(report)
	check(field._home==1 and field.is_processing(),"Opposite side and new day")
	await capture(field,"battle-shock",.94)
	field._motion.pressed.emit()
	check(not field.is_processing() and field._replay.disabled,"Motion disabled")
	field._motion.pressed.emit()
	check(field.is_processing(),"Manual replay")
	for i in 12:
		field._process(.05)
		report.battle.combat_days+=1
		panel._apply(report)
	check(field._clock>.55,"Fast updates do not stall the volley")
	field._process(2.)
	check(not field.is_processing(),"Effects stop after action")
	check(field._slots.has("0_front_4"),"Active front")
	host.state.player_tag="NEUTRAL"
	panel._apply(report)
	check(not field.visible and field._slots.is_empty(),"Outsider hidden")
	host.state.player_tag="JASH"
	report.public_only=true
	panel._apply(report)
	check(not field.visible and not panel.damage_log.visible and board.attacks.is_empty(),"No public replay or rolls")
	report.public_only=false
	report.battle.sides[1].unknown=true
	panel._apply(report)
	check(not field.visible and not field.is_processing(),"Unknown side hidden")
	print("Battle presentation QA failures: ",failures)
	quit(0 if failures==0 else 1)
