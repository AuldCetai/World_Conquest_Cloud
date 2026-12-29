extends RefCounted
## Small, shared pieces for the campaign, chronicle browser and options.
## All ornaments are rasterised once; the HUD never polls for new controls.
const GOLD := Color("#e6bc73")
const PAPER := Color("#fff1cc")
const DARK := Color("#1b160d")
static var _images: Dictionary = {}

static func _icon(key: String, w: int, h: int, shapes: String) -> Texture2D:
	if _images.has(key): return _images[key]
	var svg := '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' % [w,h,w,h]
	svg += '<defs><linearGradient id="brass" x2="0" y2="1"><stop stop-color="#fff0b0"/><stop offset="1" stop-color="#c89339"/></linearGradient></defs>'
	var image := Image.new()
	if image.load_svg_from_string(svg + shapes + '</svg>') != OK: return null
	_images[key] = ImageTexture.create_from_image(image)
	return _images[key]

static func _switch(active: bool, disabled: bool, mirror: bool) -> Texture2D:
	var x := 29 if active != mirror else 11
	var rail := "#465e40" if active else "#101920"
	var cap := "url(#brass)" if active else "#adb1a6"
	var edge := "#e6bc73" if active else "#928569"
	var path := '<g opacity="%s"><rect x="1" y="2" width="38" height="18" rx="9" stroke="%s" fill="%s"/>' % ["0.46" if disabled else "1",edge,rail]
	path += '<circle cx="%d" cy="11" r="7" stroke="#151b17" fill="%s"/>' % [x,cap]
	if active:
		path += '<path d="M%d 11 l2 2 4 -5" fill="none" stroke="#2b271a" stroke-width="1.7"/>' % (x-3)
	return _icon("lever%d%d%d"%[int(active),int(disabled),int(mirror)],40,22,path+"</g>")

static func _mark(active: bool, disabled: bool, radio: bool) -> Texture2D:
	var shape := '<circle cx="10" cy="10" r="8"/>' if radio else '<path d="M4 2h12l2 2v12l-2 2H4l-2-2V4z"/>'
	var body := '<g opacity="%s"><g fill="#121e24" stroke="#edc579" stroke-width="1.5">%s</g>' % ["0.45" if disabled else "1",shape]
	if active:
		body += '<circle cx="10" cy="10" r="4.5" fill="url(#brass)"/>' if radio else '<path d="M5 10l3 3.5L15 6" fill="none" stroke="#ffe096" stroke-width="2.6"/>'
	return _icon("mark%d%d%d"%[int(active),int(disabled),int(radio)],20,20,body+"</g>")

static func plate(bg: String, edge: String, pad := 0, radius := 3) -> StyleBoxFlat:
	var p := StyleBoxFlat.new()
	p.bg_color = Color(bg)
	p.border_color = Color(edge)
	p.set_border_width_all(1)
	p.set_corner_radius_all(radius)
	p.set_content_margin_all(pad)
	return p

static func details(t: Theme) -> void:
	for active in [true, false]:
		for disabled in [true, false]:
			var key := ("checked" if active else "unchecked") + ("_disabled" if disabled else "")
			t.set_icon(key, "CheckButton", _switch(active,disabled,false))
			t.set_icon(key+"_mirrored", "CheckButton", _switch(active,disabled,true))
			for kind in ["CheckBox","Tree","PopupMenu"]:
				t.set_icon(key, kind, _mark(active,disabled,false))
				t.set_icon("radio_"+key, kind, _mark(active,disabled,true))
	for kind in ["CheckBox","CheckButton"]:
		t.set_constant("h_separation",kind,8)
		t.set_color("font_hover_pressed_color",kind,PAPER)
	for state in ["close","close_pressed"]:
		var bg := "#78402a" if state=="close_pressed" else "#142732"
		var body := '<path d="M5 1h12l4 4v12l-4 4H5l-4-4V5Z" fill="%s" stroke="#daaf62"/><path d="M7 7l8 8m0-8-8 8" stroke="#ffedc8" stroke-width="2"/>' % bg
		t.set_icon(state,"Window",_icon(state,22,22,body))
	t.set_color("font_color","TooltipLabel", Color.WHITE)
	t.set_stylebox("panel","TooltipPanel",plate("#0b1c25f9","#c49c59",9,4))
	t.set_color("font_color","ProgressBar",Color.WHITE)
	t.set_color("font_outline_color","ProgressBar",Color("#101b21"))
	t.set_constant("outline_size","ProgressBar",3)
	t.set_stylebox("background","ProgressBar",plate("#0b151d","#8c7147",2))
	t.set_stylebox("fill","ProgressBar",plate("#497455","#b2b878",0))
	t.set_icon("clear","LineEdit",_icon("clear",18,18,'<circle cx="9" cy="9" r="8" fill="#19282a" stroke="#bca073"/><path d="M6 6l6 6m0-6-6 6" stroke="#ffe7b0" stroke-width="1.7"/>'))
	t.set_color("clear_button_color","LineEdit",Color.WHITE)
	t.set_color("clear_button_color_pressed","LineEdit",GOLD)

static func lists(t: Theme, light := false) -> void:
	for kind in ["ItemList","Tree"]:
		if kind=="ItemList":
			t.set_stylebox("panel",kind,plate("#eee1c5" if light else "#0a1921","#8d774e",6))
			t.set_stylebox("focus",kind,plate("#00000000","#eac57b"))
			t.set_constant("v_separation",kind,7)
			t.set_color("font_color",kind,DARK if light else PAPER)
		t.set_color("font_selected_color",kind,Color.WHITE)
		t.set_color("font_hovered_selected_color",kind,Color.WHITE)
		t.set_color("font_hovered_color",kind,DARK if light else PAPER)
		for state in ["selected","selected_focus","hovered_selected","hovered_selected_focus"]:
			t.set_stylebox(state,kind,plate("#365451","#e8bc70" if state.ends_with("focus") else "#897955",2))
		t.set_stylebox("hovered",kind,plate("#d5be96" if light else "#273e43","#9a855a",2))
	for kind in ["HSeparator","VSeparator"]:
		var rule := StyleBoxLine.new()
		rule.color=Color("#917548" if light else "#877552a0")
		rule.vertical=kind=="VSeparator"
		t.set_stylebox("separator",kind,rule)
	var folder := '<path d="M1 4h7l2 2h9v12H1z" fill="#a16b28" stroke="#573916"/><path d="M1 8h18v9H1z" fill="url(#brass)" stroke="#62431f"/>'
	var sheet := '<path d="M4 1h8l4 4v14H4z" fill="#f3deb1" stroke="#705837"/><path d="M12 1v5h4M7 9h6m-6 3h6m-6 3h4" fill="none" stroke="#6b5130"/>'
	t.set_icon("folder","FileDialog",_icon("folder",20,20,folder))
	t.set_icon("file","FileDialog",_icon("file",20,20,sheet))
	t.set_color("folder_icon_color","FileDialog",Color.WHITE)

static func window(t: Theme) -> void:
	var border := plate("#102631","#d9ae65",5)
	border.set_expand_margin_all(4)
	border.set_expand_margin(SIDE_TOP,30)
	border.set_content_margin(SIDE_TOP,30)
	t.set_stylebox("embedded_border","Window",border)
	t.set_stylebox("embedded_unfocused_border","Window",border)
	t.set_color("title_color","Window",PAPER)
	t.set_font_size("title_font_size","Window",18)
	if t.default_font != null: t.set_font("title_font","Window",t.default_font)
	t.set_stylebox("panel","AcceptDialog",plate("#13232b","#866738",12))

static func formation_icon(formation: String) -> Texture2D:
	var pattern: Array = {
		"line":["1111111","1111111"],
		"column":["0011100","0011100","0011100","0011100"],
		"wedge":["0001000","0011100","0110110","1100011"],
		"skirmish":["1010101","0000000","0101010"]
	}.get(formation,[])
	var body := '<rect x="0.5" y="0.5" width="41" height="25" rx="3" fill="#10212a" stroke="#ad8c52"/>'
	for y in pattern.size():
		for x in 7:
			if pattern[y][x]=="1":
				body+='<rect x="%d" y="%d" width="4" height="3.5" rx=".7" fill="url(#brass)"/>' % [4+x*5,14-pattern.size()*2.5+y*5]
	return _icon(formation,42,26,body)

