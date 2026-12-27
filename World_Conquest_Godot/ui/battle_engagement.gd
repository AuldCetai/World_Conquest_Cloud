extends Control
## A visual replay of the last resolved exchange. This node never advances
## time, rolls dice, chooses targets, or writes to the campaign state.
const Style = preload("res://ui/campaign_style.gd")
const HEIGHT := 104.
const GUTTER := 106.
const DURATION := 1.68
const ALLY := Color("#6ed3c5")
const FOE := Color("#f7815b")
const GOLD := Color("#e8bf76")
const NIGHT := Color("#10242c")
static var motion_allowed := true
static var _figures := {}
var _day := ""
var _phase := ""
var _clock := DURATION
var _frame := -1
var _slots := {}
var _rear := {}
var _action := {}
var _moves: Array[Dictionary] = []
var _hits := {}
var _focus := ""
var _home := -1
var _frontage := 9
var _widths := [9,9]
var _replay: Button
var _motion: Button

func _init() -> void:
	name = "Engagement"
	hide()
	set_process(false)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	anchor_right = 1.
	clip_contents = true
	_replay = _button("Replay",31.,replay)
	_motion = _button("",64.,_toggle)
	_replay.tooltip_text = "Replay the latest recorded attacks. The simulation and dice stay unchanged."
	_motion.tooltip_text = "Toggle battle animation for this session. Results stay visible."
	_update_controls()

func _button(title: String,y: float,action: Callable) -> Button:
	var btn := Button.new()
	btn.text = title
	btn.name = "BattleReplay" if title else "BattleMotion"
	btn.focus_mode = Control.FOCUS_NONE
	btn.mouse_default_cursor_shape = Control.CURSOR_POINTING_HAND
	btn.add_theme_font_size_override("font_size",13)
	btn.add_theme_color_override("font_color",Style.INK)
	btn.add_theme_color_override("font_disabled_color",Color("#94a6aa"))
	for mode: String in ["normal","hover","pressed","disabled"]:
		var panel := StyleBoxFlat.new()
		panel.set_border_width_all(1)
		panel.set_corner_radius_all(3)
		panel.bg_color = Color("#283c40") if mode!="hover" else Color("#4c4330")
		panel.border_color = Color("#98815b") if mode!="hover" else GOLD
		btn.add_theme_stylebox_override(mode,panel)
	btn.position = Vector2(8,y)
	btn.size = Vector2(89,26)
	btn.pressed.connect(action)
	add_child(btn)
	return btn

func _update_controls() -> void:
	_motion.text = "Motion on" if motion_allowed else "Motion off"
	_replay.disabled = not motion_allowed or _moves.is_empty()

func _toggle() -> void:
	motion_allowed = not motion_allowed
	_update_controls()
	replay()

func replay() -> void:
	_clock = 0. if visible and not _replay.disabled else DURATION
	_frame = -1
	set_process(_clock<DURATION)
	queue_redraw()

func _process(delta: float) -> void:
	if not is_visible_in_tree() or not motion_allowed:
		_clock = DURATION
		set_process(false)
		queue_redraw()
		return
	_clock = minf(DURATION,_clock+delta)
	var frame := int(_clock*30.)
	if frame!=_frame or _clock>=DURATION:
		_frame = frame
		queue_redraw()
	if _clock>=DURATION: set_process(false)

func focus_regiment(unit: String) -> void:
	if _focus==unit: return
	_focus = unit
	queue_redraw()

func reset() -> void:
	hide()
	set_process(false)
	_day = ""
	_focus = ""
	_home = -1
	_slots.clear()
	_rear.clear()
	_action.clear()
	_moves.clear()
	_hits.clear()

static func _kind(unit: Dictionary, models: Dictionary, rear: bool) -> int:
	var type := str(unit.get("unit",""))
	var info: Dictionary = models.get(type,{})
	var role := str(info.get("group",type))
	if rear or role=="artillery": return 2
	if role=="cavalry": return 1
	return 0

func update_report(state: Dictionary,report: Dictionary,top: float) -> void:
	var battle: Dictionary = report.get("battle",{})
	var sides: Array = battle.get("sides",[])
	var tag := str(state.get("player_tag",""))
	var own := -1
	if tag.is_empty() or tag=="Neutral" or report.get("public_only",false) or battle.get("public_only",false) or battle.get("status","active")!="active" or sides.size()!=2:
		reset()
		return
	for i in sides.size():
		if sides[i].get("unknown",false):
			reset()
			return
		if tag in sides[i].get("tags",[]): own = i
	if own<0:
		reset()
		return
	_home = own
	_widths = [sides[0].get("front",[]).size(),sides[1].get("front",[]).size()]
	_frontage = maxi(9,maxi(_widths[0],_widths[1]))
	_phase = str(battle.get("phase",""))
	_slots.clear()
	_rear.clear()
	_action.clear()
	_moves.clear()
	_hits.clear()
	var models := {}
	for entry: Dictionary in state.get("military",{}).get("unit_roster",[]): models[entry.id]=entry
	var losses: Dictionary = battle.get("daily_damage",{})
	for i in 2:
		for row: String in ["back","front"]:
			var ids: Array = sides[i].get(row,[])
			for col in ids.size():
				if ids[col]==null: continue
				var id := str(ids[col])
				var u: Dictionary = report.get("units",{}).get(id,{})
				if u.is_empty(): continue
				var kind := _kind(u,models,row=="back")
				_slots[id]=Vector3i(i,col,kind)
				if kind==2: _rear[Vector2i(i,col)]=true
				var damage: Dictionary = losses.get(id,{})
				var fell := int(damage.get("men",0))+int(damage.get("pursuit",0))
				if fell>0: _hits[id] = fell
	var history: Array = battle.get("history",[])
	if not history.is_empty():
		for roll: Dictionary in history[-1].get("dice",[]):
			var src := str(roll.get("unit",""))
			var dst := str(roll.get("target",""))
			if not _slots.has(src) or not _slots.has(dst): continue
			var start: Vector3i = _slots[src]
			var end: Vector3i = _slots[dst]
			if start.x==end.x: continue
			_action[src]=true
			_moves.append({"src":src,"dst":dst,"a":start,"b":end,"delay":.038*((start.y*5)%9)+.066*start.x+.093*start.z})
	offset_top = top
	offset_bottom = top+HEIGHT
	show()
	_update_controls()
	var key := "%s/%s/%s/%s"%[tag,battle.get("province",""),battle.get("combat_days",0),_phase]
	if key!=_day:
		_day = key
		# At high game speeds several reports can arrive during one volley.
		# Keep its clock moving while replacing the plots with the latest data.
		# Starting from zero every day would freeze all impacts on the first frame.
		if not is_processing() or _clock>=1.32 or _replay.disabled: replay()
	queue_redraw()

static func _figure(kind: int,friendly: bool) -> Texture2D:
	var key := kind+int(friendly)*3
	if _figures.has(key): return _figures[key]
	var color := "#70cfb9" if friendly else "#ee7751"
	var shade := "#235859" if friendly else "#852e24"
	# A 72 x 22 miniature unit takes one draw command. A paired field gun,
	# three mounted figures or a rank of spearmen face local +Y.
	var svg := '<svg width="72" height="22" xmlns="http://www.w3.org/2000/svg"><g stroke-linecap="round" stroke-linejoin="round">'
	var count: int = [5,3,2][kind]
	for i in count:
		var step: float = [12.,18.,24.][kind]
		var x := 36.+(i-(count-1)*.5)*step
		svg += '<g transform="translate(%.1f,0)">'%x
		if kind==2:
			svg += '<rect x="-7" y="2" width="14" height="8" fill="#b79054" stroke="#181714"/><path d="M-7 1V12M7 1V12" stroke="#343230" stroke-width="4"/><path d="M-7 3V10M7 3V10" stroke="#c3a97a" stroke-width="1"/><rect x="-3" y="1" width="6" height="15" rx="1" fill="#756549" stroke="#151b1e"/><path d="M-4 14H4M-2 7H2" stroke="#edcd89" stroke-width="2"/><circle cy="3" r="2" fill="'+color+'"/>'
		else:
			if kind==1:
				svg += '<path d="M-5 4Q0 -3 5 4L4 13L2 20H-2L-4 14Z" fill="#b7854f" stroke="#161616" stroke-width="1.5"/><path d="M0 10V17" stroke="#f8d8a0" stroke-width="2"/>'
			svg += '<path d="M-5 10Q-6 -1 0 1Q6 -1 5 10L0 13Z" fill="'+shade+'" stroke="#061820"/><rect x="-4.8" y="5" width="9.6" height="5" rx="1.6" fill="'+color+'"/><circle cy="7" r="3" fill="#172326" stroke="#c2b190" stroke-width=".8"/><path d="M-2 8L0 10L2 8" stroke="#ffda90" stroke-width="1" fill="none"/><path d="M4 8L5 18" stroke="#ba9963" stroke-width="1"/><path d="M3.3 16L5.5 21L6.6 16Z" fill="#fdedbc"/>'
		svg += '</g>'
	var image := Image.new()
	if image.load_svg_from_string(svg+'</g></svg>',2.)!=OK: return null
	image.generate_mipmaps()
	var art := ImageTexture.create_from_image(image)
	_figures[key] = art
	return art

func _point(slot: Vector3i) -> Vector2:
	var width := (size.x-GUTTER)/float(_frontage)
	var x := GUTTER+(slot.y+.5+(_frontage-int(_widths[slot.x]))*.5)*width
	var y := 37. if slot.x==0 else 89.
	if slot.z==2: x += width*.315
	elif _rear.has(Vector2i(slot.x,slot.y)): x -= width*.102
	return Vector2(x,y)

func _draw() -> void:
	var w := (size.x-GUTTER)/float(_frontage)
	draw_rect(Rect2(Vector2.ZERO,size),NIGHT)
	draw_rect(Rect2(0,0,size.x,23.),Color("#27373a"))
	draw_rect(Rect2(Vector2.ZERO,size),Color("#8c7750"),false)
	var font := ThemeDB.fallback_font
	draw_string(font,Vector2(1,17),"ENGAGEMENT",HORIZONTAL_ALIGNMENT_CENTER,GUTTER,12,GOLD)
	for section in [[0,2,"LEFT WING"],[2,_frontage-4,"CENTRE"],[_frontage-2,2,"RIGHT WING"]]:
		var x := GUTTER+w*int(section[0])
		var span := w*int(section[1])
		draw_string(font,Vector2(x,17),section[2],HORIZONTAL_ALIGNMENT_CENTER,span,12,Style.INK)
		for side in [0.,1.]:
			var left := x+span*float(side)
			var extent := span*.5-51.
			var dir := 1.-2.*float(side)
			draw_line(Vector2(left+10.*dir,11),Vector2(left+extent*dir,11),Color("#aa935d"))
	for j in _frontage:
		var left := GUTTER+j*w
		if j%2==0: draw_rect(Rect2(left,23,w,80),Color("#efe4b008"))
		draw_line(Vector2(left,23),Vector2(left,103),Color("#c79f7366" if j in [0,2,_frontage-2] else "#53727445"))
		draw_line(Vector2(left+7,63),Vector2(left+w-7,63),Color("#8a927358"))
	for i in 2:
		var tint := ALLY if _home==i else FOE
		draw_rect(Rect2(GUTTER,23 if i==0 else 101,size.x-GUTTER,2),Color(tint,.81))
	var live := _clock<DURATION
	for move: Dictionary in _moves:
		if move.src==_focus:
			var start := _point(move.a)
			var end := _point(move.b)
			var dir := start.direction_to(end)
			var tip := end-dir*10.
			draw_line(start,tip,GOLD,2.,true)
			draw_colored_polygon(PackedVector2Array([tip,tip-dir*9.+dir.orthogonal()*4.,tip-dir*9.-dir.orthogonal()*4.]),GOLD)
		elif live: _attack(move)
	for id: String in _slots:
		var slot: Vector3i = _slots[id]
		var point := _point(slot)
		var rear := slot.z==2
		if live and _phase=="Shock" and not rear and _action.has(id):
			var push := clampf((_clock-.038*((slot.y*5)%9)-.066*slot.x)/.83,0.,1.)
			point.y += sin(push*PI)*11.*(1.-slot.x*2.)
		var art := _figure(slot.z,slot.x==_home)
		var scale_factor := .59 if rear else minf(1.12,w*.012)
		if not rear and _rear.has(Vector2i(slot.x,slot.y)): scale_factor = minf(1.05,w*.0093)
		var strength := 1. if _focus.is_empty() or _focus==id else .58
		draw_set_transform(point,PI if slot.x else 0.,Vector2.ONE*scale_factor)
		if art: draw_texture_rect(art,Rect2(-36,-11,72,22),false,Color(1.,1.,1.,strength))
	draw_set_transform(Vector2.ZERO)
	if live:
		for id: String in _hits:
			var slot: Vector3i = _slots[id]
			var age := clampf((_clock-.49-.038*((slot.y*5)%9))/.86,0.,1.)
			if age<=0. or age>=1.: continue
			var a := smoothstep(0.,.11,age)*(1.-smoothstep(.64,1.,age))
			var at := _point(slot)
			at.y += (20.-4.*age)*(1.-slot.x*2.)
			if slot.z!=2: at.x += (11.-slot.x*22.)
			var label := "−%d"%int(_hits[id])
			var width := 28.+maxf(0.,label.length()-2.)*7.
			draw_rect(Rect2(at-Vector2(width*.5,8.),Vector2(width,17.)),Color(Color("#582b22"),a*.94))
			draw_string_outline(font,at+Vector2(-24,5),label,HORIZONTAL_ALIGNMENT_CENTER,48,14,2,Color(NIGHT,a))
			draw_string(font,at+Vector2(-24,5),label,HORIZONTAL_ALIGNMENT_CENTER,48,14,Color("#ffc494",a))

func _attack(move: Dictionary) -> void:
	var p := (_clock-float(move.delay))/.53
	if p<0. or p>1.8: return
	var start := _point(move.a)
	var finish := _point(move.b)
	var tint := ALLY if int(move.a.x)==_home else FOE
	var dir := start.direction_to(finish)
	start += dir*7.
	finish -= dir*8.
	var fire := _phase=="Fire"
	if p<1.:
		var to := start.lerp(finish,p)
		var tail := start.lerp(finish,maxf(0.,p-.33))
		draw_line(tail,to,Color(tint,.75),1.8 if fire else 3.2,true)
		draw_circle(to,2.1 if fire else 3.3,Color("#ffe5a7"),true,-1.,true)
	else:
		var t := (p-1.)/.8
		for i in 5:
			var ray := Vector2.from_angle(i*TAU*.2+.2)
			draw_line(finish+ray*t*7.,finish+ray*(3.+t*9.),Color("#ffcc7c",1.-t),1.5,true)
		if fire: draw_circle(finish+Vector2(5.,-4.)*t,3.+6.*t,Color("#efdfbf",.32*(1.-t)),true,-1.,true)
