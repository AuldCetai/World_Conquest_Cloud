extends Control
var app: Control
var report: Dictionary
var page := 0
var hit_boxes: Array = []

func update_report(host: Control, data: Dictionary) -> void:
	app = host; report = data
	custom_minimum_size = Vector2(940, maxf(260,report.battle.get("sides",[]).size()*265))
	queue_redraw()

func _unit(id: Variant, rect: Rect2) -> void:
	draw_rect(rect,Color("#e9dfc9")); draw_rect(rect,Color("#8b744b"),false,1)
	if id == null: return
	var unit: Dictionary = report.get("units",{}).get(str(id),{})
	if unit.is_empty(): return
	var flag: Texture2D = app._texture(str(app.map_catalog.countries.get(str(unit.owner),{}).get("flag_texture","")))
	if flag != null: draw_texture_rect(flag,Rect2(rect.position+Vector2(3,3),Vector2(24,15)),false)
	var font := ThemeDB.fallback_font
	draw_string(font,rect.position+Vector2(29,15),str(unit.get("unit","? ")).left(3).to_upper(),HORIZONTAL_ALIGNMENT_LEFT,-1,12,Color("#292316"))
	draw_string(font,rect.position+Vector2(3,31),"%d | %d%%" % [unit.get("men",0),roundi(float(unit.get("morale",0))*100)],HORIZONTAL_ALIGNMENT_LEFT,-1,12,Color("#292316"))
	var bar := Rect2(rect.position+Vector2(3,rect.size.y-6),Vector2(rect.size.x-6,3)); draw_rect(bar,Color("#a88970")); bar.size.x *= clampf(float(unit.get("morale",0)),0,1); draw_rect(bar,Color("#4d8857"))
	hit_boxes.append({"rect":rect,"text":"%s\n%s / %s\n%d men; morale %.1f%%; fortitude %.2f" % [str(id),unit.owner,unit.army,unit.get("men",0),float(unit.get("morale",0))*100,unit.get("fortitude",1)]})

func _draw() -> void:
	if report.is_empty(): return
	hit_boxes.clear()
	var font := ThemeDB.fallback_font
	var rules: Dictionary = preload("res://ui/native_campaign.gd").read_json("res://data/content/battle_rules.json")
	var width := (size.x-110)/9.0
	for index in report.battle.get("sides",[]).size():
		var side: Dictionary = report.battle.sides[index]
		var y: float = index*265.0
		if side.get("unknown",false):
			draw_string(font,Vector2(4,y+20),", ".join(side.get("tags",[])),HORIZONTAL_ALIGNMENT_LEFT,-1,18,Color("#292316"))
			draw_string(font,Vector2(4,y+70),"Unknown deployment, general and stratagem (espionage TODO)",HORIZONTAL_ALIGNMENT_LEFT,-1,16,Color("#665334"))
			continue
		var strategy: Dictionary = rules.stratagems.get(str(side.get("stratagem","hold")),{})
		var names := PackedStringArray()
		for tag: String in side.get("tags",[]): names.append(str(app.map_catalog.countries.get(tag,{}).get("short_name",tag)))
		draw_string(font,Vector2(4,y+18),"%s | Founding general: %s | %s" % [", ".join(names),str(side.get("general","")) if not str(side.get("general","")).is_empty() else "Unassigned",strategy.get("name","Hold")],HORIZONTAL_ALIGNMENT_LEFT,size.x-8,17,Color("#292316"))
		var skills: Dictionary = side.get("skills",{})
		hit_boxes.append({"rect":Rect2(0,y,size.x,24),"text":"Founding commander: Fire %s / Shock %s / Maneuver %s. Reinforcements do not change these bonuses.\n%s: attack x%.2f, defense x%.2f. Counters %s." % [skills.get("fire",0),skills.get("shock",0),skills.get("maneuver",0),strategy.get("name","Hold"),strategy.get("attack",1),strategy.get("defense",1),strategy.get("counters","")]})
		for section: Array in [[0,2,"LEFT (2)"],[2,5,"CENTRE (5)"],[7,2,"RIGHT (2)"]]:
			draw_string(font,Vector2(110+int(section[0])*width,y+38),str(section[2]),HORIZONTAL_ALIGNMENT_CENTER,int(section[1])*width,13,Color("#665334"))
		for row in 2:
			var key := "front" if row==0 else "back"
			draw_string(font,Vector2(4,y+68+row*46),key.capitalize(),HORIZONTAL_ALIGNMENT_LEFT,-1,15,Color("#292316"))
			for column in 9: _unit(side.get(key,[])[column],Rect2(110+column*width,y+45+row*46,width-3,42))
		for column in [2,7]: draw_line(Vector2(108+column*width,y+42),Vector2(108+column*width,y+135),Color("#6b5336"),2)
		for n in 2:
			var key := "reserve" if n==0 else "retreated"
			var entries: Array = side.get(key,[])
			draw_string(font,Vector2(4,y+159+n*48),key.capitalize()+" (%d)"%entries.size(),HORIZONTAL_ALIGNMENT_LEFT,-1,13,Color("#292316"))
			for j in mini(12,maxi(0,entries.size()-page*12)): _unit(entries[j+page*12],Rect2(110+j*(size.x-110)/12,y+137+n*48,(size.x-110)/12-3,42))
		if side.get("flank_collapsed",[]).has(true): draw_string(font,Vector2(110,y+250),"Flank collapse: 25% current morale shock applied",HORIZONTAL_ALIGNMENT_LEFT,-1,13,Color("#943d30"))

func _gui_input(event: InputEvent) -> void:
	if event is InputEventMouseMotion:
		tooltip_text = ""
		for hit: Dictionary in hit_boxes:
			if hit.rect.has_point(event.position): tooltip_text = hit.text; break
