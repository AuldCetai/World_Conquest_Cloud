extends Control
var persons: Dictionary
var boxes: Dictionary={}
var edges: Array=[]
var font: Font
var app: Control
var dynasty := ""
var stamp := ""
var pending := false

func configure(records: Dictionary) -> void:
	boxes.clear();edges.clear();custom_minimum_size=Vector2.ZERO
	persons=records; font=ThemeDB.fallback_font; mouse_filter=Control.MOUSE_FILTER_STOP
	var depths: Dictionary={}
	for id: String in persons: depths[id]=0
	for generation in 20:
		var changed:=false
		for id: String in persons:
			for parent: String in persons[id].get("parents",[]):
				if depths.has(parent) and int(depths[id])<=int(depths[parent]): depths[id]=int(depths[parent])+1;changed=true
		if not changed: break
	var columns: Dictionary={}
	for id: String in persons:
		var depth: int=depths[id]; var col: int=columns.get(depth,0); columns[depth]=col+1
		boxes[id]=Rect2(20+col*245,30+depth*140,225,95)
		custom_minimum_size=custom_minimum_size.max(boxes[id].end+Vector2(25,25))
	for id: String in persons:
		for parent: String in persons[id].get("parents",[]):
			if boxes.has(parent): edges.append({"a":parent,"b":id,"kind":"parent"})
		var partner: String=persons[id].get("partner","")
		if boxes.has(partner) and id<partner: edges.append({"a":id,"b":partner,"kind":"spouse"})
		for former: String in persons[id].get("previous_partners",[]):
			if boxes.has(former) and id<former: edges.append({"a":id,"b":former,"kind":"former"})
	queue_redraw()

func _draw() -> void:
	for edge: Dictionary in edges:
		var a: Vector2=boxes[edge.a].get_center();var b: Vector2=boxes[edge.b].get_center()
		if edge.kind=="former": draw_dashed_line(a,b,Color("#427795"),2,7)
		else: draw_line(a,b,Color("#8b6827") if edge.kind=="parent" else Color("#427795"),2)
	for id: String in boxes:
		var rect: Rect2=boxes[id];var p: Dictionary=persons[id]
		draw_rect(rect,Color("#e9dfc6") if p.get("alive",true) else Color("#c2bbab"));draw_rect(rect,Color("#78634c"),false,2)
		var lines: Array=[p.name,("")+str(int(p.age))+(" years" if p.get("alive",true) else " at death"),str(p.get("dynasty","")),"ADM %d / DIP %d / MIL %d" % [p.skills.administrative,p.skills.diplomatic,p.skills.military]]
		for line in 4: draw_string(font,rect.position+Vector2(8,19+line*21),preload("res://ui/localization.gd").text(str(lines[line])),HORIZONTAL_ALIGNMENT_LEFT,rect.size.x-16,14,Color("#292316"))

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		tooltip_text=""
		for id: String in boxes:
			if not boxes[id].has_point(event.position): continue
			var p: Dictionary=persons[id]
			tooltip_text=str(p.name)+"\n"+str(p.get("provenance",""))+"\n"+str(p.get("source","Generated family record"))
			if p.has("monthly_death_chance"): tooltip_text+="\nMonthly mortality: %.3f%%" % [100.0*float(p.monthly_death_chance)]
			break

func _process(_delta: float) -> void:
	if app==null or pending or not is_visible_in_tree(): return
	var next:=str(app.state.get("date",{}))+str(app.state.get("developer",{}).get("show_person_chances",false))
	if next==stamp: return
	stamp=next; pending=true; app._after_day(self,_refresh)

func _refresh() -> void:
	pending=false
	if is_queued_for_deletion(): return
	configure(preload("res://ui/native_campaign.gd").invoke("dynasty",{"dynasty":dynasty}).get("persons",{}))
