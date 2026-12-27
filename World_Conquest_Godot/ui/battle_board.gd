extends Control
var app: Control
var report: Dictionary
var page := 0
var hit_boxes: Array = []
var frontage := 9
var phased := false
var page_count := 1
var attacks := {}
var rules: Dictionary = preload("res://ui/native_campaign.gd").read_json("res://data/content/battle_rules.json")
const Style = preload("res://ui/campaign_style.gd")
const Command = preload("res://ui/battle_command.gd")
const Engagement = preload("res://ui/battle_engagement.gd")
var engagement: Engagement
const PAGE_SIZE := 12
const SIDE_BAND := 62.0
const ROW := 66.0
const POOL := 40.0
const MIDDLE := 28.0
const LABEL := 106.0
const STRIP := 45.0
var _hover := ""

func _ready() -> void:
	mouse_exited.connect(func():
		if not _hover.is_empty():
			_hover = ""
			if engagement!=null: engagement.focus_regiment("")
			queue_redraw())

func update_report(host: Control, data: Dictionary) -> void:
	app = host; report = data
	frontage = 9
	for side: Dictionary in data.battle.get("sides",[]): frontage = maxi(frontage, side.get("front",[]).size())
	phased = data.battle.get("combat_mode","") == "japan_phases"
	if phased:
		page_count = 1
		if engagement==null:
			engagement = Engagement.new()
			add_child(engagement)
		var sides: Array = data.battle.get("sides",[])
		engagement.update_report(app.state,data,STRIP+(_side_height(sides[0]) if not sides.is_empty() else 0.))
		var height := STRIP + (Engagement.HEIGHT if engagement.visible else MIDDLE) * maxi(sides.size()-1,0)
		for side: Dictionary in data.battle.get("sides",[]):
			height += _side_height(side)
			if not side.get("unknown",false):
				for key in ["reserve","retreated"]:
					page_count = maxi(page_count,ceili(side.get(key,[]).size() / float(PAGE_SIZE)))
		custom_minimum_size = Vector2(940,height)
		attacks.clear()
		var history: Array = data.battle.get("history",[])
		if not history.is_empty() and not data.get("public_only",false) and not data.battle.get("public_only",false):
			for roll: Dictionary in history[-1].get("dice",[]):
				attacks[str(roll.get("unit",""))] = roll
	else:
		if engagement!=null: engagement.reset()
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
	if phased:
		_phase_strip()
		var offset := STRIP
		for index in report.battle.sides.size():
			var side: Dictionary = report.battle.sides[index]
			if index > 0:
				if engagement.visible:
					offset += Engagement.HEIGHT
				else:
					_centre_line(offset)
					offset += MIDDLE
			_draw_side(index,side,offset)
			offset += _side_height(side)
		return
	var width := (size.x-110)/9.0
	for index in report.battle.get("sides",[]).size():
		var side: Dictionary = report.battle.sides[index]
		var y: float = index*265.0
		if side.get("unknown",false):
			draw_string(font,Vector2(4,y+20),", ".join(side.get("tags",[])),HORIZONTAL_ALIGNMENT_LEFT,-1,18,Color("#292316"))
			draw_string(font,Vector2(4,y+70),"Only participants can see the full deployment and command.",HORIZONTAL_ALIGNMENT_LEFT,-1,16,Color("#665334"))
			continue
		var strategy: Dictionary = rules.stratagems.get(str(side.get("stratagem","hold")),{})
		var names := PackedStringArray()
		for tag: String in side.get("tags",[]): names.append(str(app.map_catalog.countries.get(tag,{}).get("short_name",tag)))
		draw_string(font,Vector2(4,y+18),preload("res://ui/localization.gd").text("%s | Founding general: %s | %s" % [", ".join(names),str(side.get("general","")) if not str(side.get("general","")).is_empty() else "Unassigned",strategy.get("name","Hold")]),HORIZONTAL_ALIGNMENT_LEFT,size.x-8,17,Color("#292316"))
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
	if phased and event is InputEventMouseMotion:
		var under := ""
		for hit: Dictionary in hit_boxes:
			if hit.rect.has_point(event.position):
				under = str(hit.get("unit",""))
				break
		if _hover != under:
			_hover = under
			if engagement!=null: engagement.focus_regiment(_hover)
			queue_redraw()
	elif event is InputEventMouseMotion:
		tooltip_text = ""
		for hit: Dictionary in hit_boxes:
			if hit.rect.has_point(event.position): tooltip_text = hit.text; break

# Japan resolves the same roll throughout a phase. Show the roll once per
# side and keep the attack details on the corresponding regiment.
func _get_tooltip(at: Vector2) -> String:
	if not phased:
		return tooltip_text
	for hit: Dictionary in hit_boxes:
		if hit.rect.has_point(at):
			return hit.text
	return ""

func _side_height(side: Dictionary) -> float:
	if side.get("unknown",false):
		return SIDE_BAND + 6
	var h := SIDE_BAND + 2.0 * ROW + 8.0
	for key in ["reserve","retreated"]:
		if not side.get(key,[]).is_empty():
			h += POOL
	return h

func _ink(point: Vector2, width: float, title: String, px: int, color: Color, centered := false) -> void:
	title=preload("res://ui/localization.gd").text(title)
	var font := get_theme_font("font","Label") if px >= 16 else ThemeDB.fallback_font
	var alignment := HORIZONTAL_ALIGNMENT_CENTER if centered else HORIZONTAL_ALIGNMENT_LEFT
	draw_string(font,point.round(),title,alignment,width,px,color)

func _phase_strip() -> void:
	var b: Dictionary = report.battle
	var phase := str(b.get("phase",""))
	if phase.is_empty():
		var title := "Battle in progress"
		if report.get("public_only", false):
			title += "    ·    " + str(b.get("intel_source", "Distant banners"))
		_ink(Vector2(0,29),size.x,title,20,Style.PAPER_INK,true)
		return
	var current := int(b.get("phase_day",1))
	var length := int(b.get("phase_length",3))
	var next := "Shock" if phase == "Fire" else "Fire"
	var day := int(b.get("combat_days",1))
	_ink(Vector2(6,29),238,"Battle day %d" % day,21,Style.PAPER_INK)
	var future := "%s tomorrow" % next if length == current else "%s in %d days" % [next,length-current+1]
	_ink(Vector2(size.x-213,29),212,future,18,Style.PAPER_MUTED,true)
	var centre := size.x * .5
	for i in 2:
		var name_phase := "Fire" if i == 0 else "Shock"
		var active := phase == name_phase
		var left := centre - 206.0 + i * 208.0
		var frame := Rect2(left,3,204,36)
		draw_rect(frame,Style.NAVY if active else Color("#ccb89170"))
		draw_rect(frame,Style.GOLD if active else Color("#ac966e"),false,1.5)
		var icon_at := Vector2(left+21.,21.)
		var symbol := Color("#ffd27a") if active else Color("#856338")
		if i==0:
			draw_circle(icon_at+Vector2(-1,2),6.,symbol,true,-1.,true)
			draw_arc(icon_at+Vector2(1,-2.),5.,-2.,-.32,9,symbol,1.8,true)
			for k in 5:
				var ray := Vector2.from_angle(k*TAU*.2)
				draw_line(icon_at+Vector2(7,-7)+ray*2.,icon_at+Vector2(7,-7)+ray*4.,symbol,1.4,true)
		else:
			for side in [-1.,1.]:
				var direction := Vector2(float(side),-1.)
				draw_line(icon_at-direction*8.,icon_at+direction*8.,symbol,2.4,true)
				var hilt := icon_at-direction*4.
				draw_line(hilt-direction.orthogonal()*3.,hilt+direction.orthogonal()*3.,symbol,1.9,true)
		_ink(Vector2(left+31,27),74,name_phase,20,Style.INK if active else Style.PAPER_MUTED,true)
		for j in length:
			var at := Vector2(left+108.+(j+.5)*89./maxi(length,1),21)
			var diamond := PackedVector2Array([at+Vector2.UP*7,at+Vector2.RIGHT*7,at+Vector2.DOWN*7,at+Vector2.LEFT*7])
			var lit := active and j < current
			draw_colored_polygon(diamond,Color("#fed986") if lit else (Color("#3a4850") if active else Color("#b29c76")))
			if active:
				diamond.append(diamond[0])
				draw_polyline(diamond,Style.GOLD,1.0,true)
	hit_boxes.append({"rect":Rect2(0,0,size.x,44),"text":"%s    ·    Day %d of %d\nEach side rolls once per phase. Strength and morale update every day." % [phase,current,length]})

func _centre_line(y: float) -> void:
	var w := (size.x - LABEL) / float(frontage)
	draw_rect(Rect2(0,y,size.x,MIDDLE),Color("#c6ae7d66"))
	_ink(Vector2(4,y+19),LABEL-5,"Formation",15,Style.PAPER_MUTED)
	for section in [[0,2,"Left wing"],[2,frontage-4,"Centre"],[frontage-2,2,"Right wing"]]:
		var x := LABEL+int(section[0])*w
		var width := int(section[1])*w
		var mid := x+width*.5
		draw_line(Vector2(x+8,y+14),Vector2(mid-49,y+14),Color("#99784a"),1)
		draw_line(Vector2(mid+49,y+14),Vector2(x+width-8,y+14),Color("#99784a"),1)
		_ink(Vector2(x,y+20),width,section[2],16,Style.PAPER_INK,true)

func _draw_side(index: int, side: Dictionary, y: float) -> void:
	# Facing deployments share a column axis. Top side's guns and reserves
	# sit above its front. The bottom side's rear faces the other way.
	var upper := index == 0
	var unknown := bool(side.get("unknown",false))
	var header := y if upper or unknown else y+_side_height(side)-SIDE_BAND
	var names := PackedStringArray()
	var tags: Array = side.get("tags",[])
	for tag: String in tags:
		names.append(str(app.map_catalog.countries.get(tag,{}).get("short_name",tag)))
	var name_list := ", ".join(names)
	var band := Rect2(0,header,size.x,SIDE_BAND)
	draw_rect(band,Style.NAVY)
	draw_rect(Rect2(0,header,size.x,SIDE_BAND*.48),Color("#ffffff09"))
	draw_rect(band,Style.GOLD,false,1)
	var flag: Texture2D
	if not tags.is_empty():
		var path := str(app.map_catalog.countries.get(tags[0],{}).get("flag_texture",""))
		if not path.is_empty():
			flag = app._texture(path)
	if flag:
		draw_rect(Rect2(9,header+15,46,32),Color("#99845c"),false,1)
		draw_texture_rect(flag,Rect2(11,header+17,42,28),false)
	if unknown:
		var contact: Dictionary = side.get("observation", {})
		var source := str(contact.get("source", "Distant banners"))
		var details := "Exact deployment is hidden. A nearby commander can send scouts."
		if not contact.is_empty():
			details = "Estimated %d–%d men" % [int(contact.low), int(contact.high)]
			if contact.has("morale"): details += "    ·    " + str(contact.morale)
			if not str(contact.get("commander", "")).is_empty(): details += "    ·    " + str(contact.commander)
			var plan: Dictionary = rules.stratagems.get(str(contact.get("stratagem", "")), {})
			if plan.has("name"): details += "    ·    " + str(plan.name)
		_ink(Vector2(66,header+24),size.x-70,name_list + "    ·    " + source,19,Style.INK)
		_ink(Vector2(66,header+45),size.x-70,details,14,Style.GOLD)
		_hint(0, size.x, header, "A fort you control here or a stationary army in a neighboring province\nwith a general of Maneuver 2 or higher reports estimated strength and morale.\nAllies and subjects also share their commander and stratagem.\nOnly participants see the full deployment and daily losses.")
		return
	_draw_summary(index,side,name_list,header)
	var top := y + (SIDE_BAND if upper else 0.0) + 4
	var order := ["front","back","reserve","retreated"]
	if upper:
		order.reverse()
	var collapsed: Array = side.get("flank_collapsed",[])
	for key: String in order:
		var ids: Array = side.get(key,[])
		var pool := key in ["reserve","retreated"]
		if pool and ids.is_empty():
			continue
		var columns := PAGE_SIZE if pool else frontage
		var cell := (size.x-LABEL)/columns
		var start := page*PAGE_SIZE if pool else 0
		var title := key.capitalize()
		var height := POOL if pool else ROW
		if pool:
			title = ("Reserve" if key == "reserve" else "Routed") + " (%d)" % ids.size()
		_ink(Vector2(5,top+height*.5+4),LABEL-7,title,14 if pool else 17,Style.PAPER_INK)
		for j in (columns if pool else ids.size()):
			var id = ids[j+start] if j+start < ids.size() else null
			var rect := Rect2(roundf(LABEL+(j+(0. if pool else (frontage-ids.size())*.5))*cell),top,floorf(cell)-3,height-3)
			if pool and id == null:
				continue
			_draw_regiment(id,rect,key)
			if key == "front" and collapsed.size() == 2 and (j < 2 or j >= ids.size()-2) and collapsed[0 if j < 2 else 1]:
				draw_rect(rect,Color("#ac48352a"))
				if id == null:
					_ink(rect.position+Vector2(0,36),rect.size.x,"Broken",14,Color("#90362a"),true)
					hit_boxes.append({"rect":rect,"text":"Flank collapsed. The line lost %.0f%% of its remaining morale." % (100*float(rules.get("japan_phases",{}).get("flank_shock",.1)))})
		if not pool:
			for boundary in [2,ids.size()-2]:
				var pos := Vector2(LABEL-2+(boundary+(frontage-ids.size())*.5)*cell,top)
				draw_line(pos,pos+Vector2(0,height-3),Color("#755535"),2)
		top += height

func _draw_summary(index: int, side: Dictionary, names: String, y: float) -> void:
	var b: Dictionary = report.battle
	var defender := int(b.get("defender_side",-1))
	var role := "" if defender < 0 else ("Defender" if index == defender else "Attacker")
	var strategy: Dictionary = rules.stratagems.get(str(side.get("stratagem","hold")),{})
	var career: Dictionary = side.get("jp_command", {})
	var general := str(side.get("general_name",""))
	if general.is_empty():
		general = str(side.get("general",""))
	if general.is_empty():
		general = "Command lost" if side.get("command_lost", false) else "No general"
	var skill: Dictionary = side.get("skills",{})
	var count := int(side.get("men",0))
	var loss := int(side.get("losses_today",0))
	var morale := float(side.get("morale",0))
	var delta := 100.0*float(side.get("morale_change",0))
	var die := int(side.get("die",-1))
	var phase := str(b.get("phase","Fire"))
	var penalty := int(b.get("terrain_penalty",0)) if index != defender and defender >= 0 else 0
	var diff := int(skill.get(phase.to_lower(),0))
	var duel: bool = b.sides.size() == 2 and not b.sides[1-index].get("unknown",false)
	if duel:
		diff = clampi(diff - int(b.sides[1-index].get("skills",{}).get(phase.to_lower(),0)),-6,6)
	var support := int(side.get("supported",0))
	if engagement!=null and engagement.visible:
		var tint := Engagement.ALLY if index==engagement._home else Engagement.FOE
		draw_rect(Rect2(1,y+1,4,SIDE_BAND-2),tint)
	var army := size.x - 616
	var spirit := army + 108
	var roll := spirit + 186
	var effects := roll + 80
	var artillery := effects + 140
	for x in [army,spirit,roll,effects,artillery]:
		draw_line(Vector2(x,y+9),Vector2(x,y+49),Color("#75603d"))
	_ink(Vector2(61,y+23),army-70,names + ("  ·  "+role if not role.is_empty() else ""),20,Style.INK)
	var tactic := str(strategy.get("name","Hold"))
	var favored: bool = not career.is_empty() and career.get("preferred","") == side.get("stratagem","")
	_ink(Vector2(61,y+45),army-70,"%s  ·  %s" % [general,tactic],13,Color("#aee7a1") if favored else Style.GOLD)
	var counter: Dictionary = rules.stratagems.get(str(strategy.get("counters","")),{})
	var command_tip := "%s    %s\n%s    Fire %d / Shock %d / Maneuver %d\n%s    Attack ×%.2f    Defense ×%.2f\nAgainst %s: +10%% attack and +8%% defense.\nOne commander is chosen at the start of each phase." % [
		names, role, general, skill.get("fire",0),skill.get("shock",0),skill.get("maneuver",0),
		strategy.get("name","Hold"),strategy.get("attack",1.0),strategy.get("defense",1.0),counter.get("name","")]
	if favored: command_tip += "\nThe commander is using the preferred stratagem."
	if side.get("command_lost", false): command_tip += "\nCommand is vacant until the next phase. The current die stands."
	_hint(0,army,y,command_tip)
	_ink(Vector2(army,y+23),108,"%d men" % count,16,Style.INK,true)
	_ink(Vector2(army,y+45),108,"−%d today" % loss if loss else "No losses",14,Color("#ffac91") if loss > 0 else Style.GOLD,true)
	_hint(army,spirit,y,"Remaining strength and today's casualties, including routs.")
	_ink(Vector2(spirit,y+20),186,"Morale  %.1f%%" % (morale*100),16,Style.INK,true)
	var bar := Rect2(spirit+17,y+26,152,6)
	draw_rect(bar.grow(1.),Color("#75603d"))
	draw_rect(bar,Color("#3a3530"))
	draw_rect(Rect2(bar.position,Vector2(152.*clampf(morale-delta*.01,0.,1.),6)),Color("#c86546"))
	bar.size.x *= clampf(morale,0,1)
	draw_rect(bar,Color("#92cf99") if morale>.4 else Color("#ee875e"))
	for i in range(1,5):
		draw_rect(Rect2(spirit+17+i*30.4,y+26,1,6),Color("#14212287"))
	_ink(Vector2(spirit,y+48),186,"%+.1f pp today" % delta,13,Color("#ffac91") if delta < 0 else Color("#bada99") if delta > 0 else Style.GOLD,true)
	_hint(spirit,roll,y,"Morale is weighted by regiment strength. Changes are in percentage points.\nReserve fatigue: −%.1f percentage points per day." % (100*absf(float(side.get("reserve_loss",0)))))
	_ink(Vector2(roll,y+19),80,"Die",13,Style.GOLD,true)
	_ink(Vector2(roll,y+48),80,str(die) if die >= 0 else "–",26,Style.INK,true)
	_hint(roll,effects,y,"One roll per side, from 0 to 9. The die is held throughout %s." % phase)
	var inset := 0.0
	if not career.is_empty():
		var icon := Command.emblem(int(career.trait_index))
		if icon:
			inset = 51.0
			var badge := Rect2(effects+7, y+7, 42, 42)
			draw_texture_rect(icon, badge, false)
			draw_rect(badge, Style.GOLD, false, 1)
			draw_rect(Rect2(effects+7,y+39,42,17), Style.NAVY)
			_ink(Vector2(effects+7,y+52),42,"R%d" % int(career.rank),13,Style.GOLD,true)
	_ink(Vector2(effects+inset,y+22),140-inset,("General %+d" if duel else phase+" %d") % diff,14,Style.INK,true)
	var guard := float(b.get("defender_reduction",0.0)) * 100.0 if index == defender else 0.0
	var effect_text := "Guard −%.0f%%" % guard if guard > 0.0 else "Terrain %d" % -penalty
	var crossing := int(side.get("crossing_penalty",0))
	if crossing>0: effect_text = "Crossing −%d" % crossing
	_ink(Vector2(effects+inset,y+44),140-inset,effect_text,14,Color("#aee7a1") if guard > 0.0 else Color("#ffac91") if penalty > 0 else Style.GOLD,true)
	var terrain := str(app.map_catalog.provinces.get(str(b.get("province","")),{}).get("terrain","Terrain"))
	var effect_tip := "Opposing commanders’ %s skills adjust the roll by up to 6 in either direction.\n%s: −%d when attacking the defending side." % [phase,terrain,int(b.get("terrain_penalty",0))]
	if guard > 0.0:
		effect_tip += "\nHolding the field reduces incoming casualties and morale damage by %.0f%%, even on open ground." % guard
	if duel and die >= 0:
		effect_tip += "\nAdjusted roll: %d %+d − %d = %d" % [die,diff,penalty,die+diff-penalty]
	if guard > 0.0 and b.get("ming_wall_reduction",0.)>0.:
		effect_tip += "\nIncludes %.0f%% protection from the Great Wall." % (100.*float(b.ming_wall_reduction))
	if crossing>0:
		effect_tip += "\nFor three days, recent arrivals lose up to %d more from their roll after crossing." % crossing
	if not career.is_empty():
		effect_tip = general + "    ·    " + Command.info(career) + "\n\n" + effect_tip
	_hint(effects,artillery,y,effect_tip)
	_ink(Vector2(artillery,y+22),size.x-artillery,"Artillery",15,Style.GOLD,true)
	_ink(Vector2(artillery,y+44),size.x-artillery,"%d covered" % support,14,Style.INK,true)
	var shield := 100.0 * float(rules.get("japan_phases",{}).get("rear_shield",0.12))
	_hint(artillery,size.x,y,"Rear artillery shields the front regiment in its column, reducing damage by %.0f%%.\nInfantry can flank one column away, cavalry two." % shield)

func _hint(left: float, right: float, y: float, text: String) -> void:
	hit_boxes.append({"rect":Rect2(left,y,right-left,SIDE_BAND),"text":text})

func _draw_regiment(slot: Variant, rect: Rect2, row: String) -> void:
	var id := str(slot)
	var unit: Dictionary = report.get("units",{}).get(id,{})
	if unit.is_empty():
		draw_rect(rect,Color("#8d70441a"))
		draw_rect(rect,Color("#9a7a4e66"),false,1)
		return
	var tag := str(unit.get("owner",""))
	var nation: Dictionary = app.map_catalog.countries.get(tag,{})
	var path := str(nation.get("flag_texture",""))
	var flag: Texture2D = app._texture(path) if not path.is_empty() else null
	var type := str(unit.get("unit",""))
	var model: Dictionary = {}
	for candidate: Dictionary in app.state.get("military",{}).get("unit_roster",[]):
		if candidate.id == type:
			model = candidate
			break
	var code := str(model.get("code",type.left(3).to_upper()))
	var morale := float(unit.get("morale",0))
	var men := int(unit.get("men",0))
	var pos := rect.position
	var w := rect.size.x
	var daily: Dictionary = report.battle.get("daily_damage",{}).get(id,{})
	var fell := int(daily.get("men",0)) + int(daily.get("pursuit",0))
	var drop := float(daily.get("morale",0))
	var pool := row == "reserve" or row == "retreated"
	var hovered := id == _hover
	var target := str(attacks.get(_hover,{}).get("target","")) == id
	var paper := Color("#f9eac9") if row != "retreated" else Color("#dec6ac")
	if hovered: paper = Color("#ffedb7")
	if target: paper = Color("#f9d1bb")
	draw_rect(Rect2(rect.position+Vector2(1,1),rect.size),Color("#6145224d"))
	draw_rect(rect,paper)
	draw_rect(rect,Color("#b1462c") if target else Color("#b17a25") if hovered else Color("#947342"),false,2 if target or hovered else 1)
	if pool:
		_ink(pos+Vector2(0,14),w,code+"  "+str(men),13,Style.PAPER_INK,true)
		_ink(pos+Vector2(0,30),w,"%d%%" % roundi(morale*100),13,Color("#884333") if morale < 0.4 else Color("#386146"),true)
	else:
		var top_color := Color("#384540") if not target else Color("#953e28")
		if hovered: top_color = Color("#67522b")
		draw_rect(Rect2(pos+Vector2.ONE,Vector2(w-2.,20.)),top_color)
		if flag: draw_texture_rect(flag,Rect2(pos+Vector2(4,5),Vector2(17,11)),false)
		var left := 23. if flag else 4.
		var loss_width := (31. if fell<100 else 36.) if fell>0 else 0.
		var room := w-left-loss_width-2.
		_ink(pos+Vector2(left,16),room,code,12 if room<34. else 13,Style.INK,true)
		if fell>0:
			var badge := pos+Vector2(w-loss_width-1.,1.)
			draw_rect(Rect2(badge,Vector2(loss_width,20.)),Color("#a13a2a"))
			_ink(badge+Vector2(0,15),loss_width,"−%d" % fell,12 if fell>=100 else 13,Color("#fff3d4"),true)
		_ink(pos+Vector2(4,38),w*.42,str(men),15 if w<80 else 17,Style.PAPER_INK,true)
		draw_line(pos+Vector2(w*.48,25),pos+Vector2(w*.48,38),Color("#b9a783"),1)
		_ink(pos+Vector2(w*.51,38),w*.48,"%d%%" % roundi(morale*100),12 if w<80 else 16,Color("#376146") if morale>.4 else Color("#923125"),true)
		var bar := Rect2(pos + Vector2(5,41),Vector2(w-10,4))
		draw_rect(bar,Color("#d4c2a3"))
		draw_rect(Rect2(bar.position,Vector2(bar.size.x*minf(1.,morale+drop),4)),Color("#bc6949"))
		draw_rect(Rect2(bar.position,Vector2(bar.size.x*clampf(morale,0,1),4)),Color("#4d8258") if morale > .4 else Color("#b14c2c"))
		var delta := "−%.1f pp" % (drop*100.0) if drop >= 0.0005 else "Steady"
		_ink(pos+Vector2(1,59),w-2,delta,13,Color("#75446b") if drop >= 0.0005 else Style.PAPER_MUTED,true)
	var phases: Dictionary = rules.get("japan_phases",{})
	var details := "%s    ·    %s    ·    %s\n%s / %s    ·    %d men    ·    Morale %.1f%%" % [
		nation.get("short_name",tag),model.get("name",type.capitalize()),row.capitalize(),unit.get("army",""),id,men,morale*100]
	details += "\nFire ×%.2f    Shock ×%.2f    Fortitude %.1f" % [model.get("fire",phases.get("Fire",{}).get(type,1)),model.get("shock",phases.get("Shock",{}).get(type,1)),unit.get("fortitude",1)]
	if not daily.is_empty():
		details += "\nToday    −%d men    ·    Morale −%.1f percentage points" % [fell,drop*100]
		if daily.get("pursuit",0) > 0:
			details += "\nIncludes %d lost during withdrawal." % int(daily.pursuit)
	var owner: Dictionary = app.state.get("countries",{}).get(tag,{})
	if tag == app.state.get("player_tag","") and owner.has("budget") and owner.has("tradition"):
		var funding := clampf(float(owner.budget.get("army_maintenance",75)),0,100)
		var tradition := clampf(float(owner.tradition),0,100)
		var research := float(owner.get("jp_tech_effects",{}).get("army_morale_pct",0))
		details += "\nMorale resistance %.1f%%    ·    Maintenance %.0f%%" % [70.0+funding*0.4+tradition*0.12+research,funding]
		details += "\nTradition +%.1f pp    ·    Research %+.1f pp" % [tradition*0.12,research]
	details += "\nMaintenance 0 / 75 / 100% gives 70 / 100 / 110% resistance.\nTradition adds up to 12 points. Resistance reduces morale damage."
	if attacks.has(id):
		var hit: Dictionary = attacks[id]
		var traits := PackedStringArray()
		if hit.get("rear",false): traits.append("Rear attack")
		if hit.get("flanking",false): traits.append("Flanking")
		if hit.get("supported",false): traits.append("Target shielded")
		details += "\nTarget %s    ·    Die %d    ·    Modified %.1f" % [hit.get("target",""),hit.get("die",0),hit.get("modified",0)]
		details += "\n%s %d men    ·    Morale pressure %.1f pp" % ["Inflicted" if hit.has("inflicted") else "Potential loss",int(hit.get("inflicted",hit.get("damage",0))),float(hit.get("morale_damage",0))*100]
		if not traits.is_empty():
			details += "\n" + "    ·    ".join(traits)
	hit_boxes.append({"rect":rect,"text":details,"unit":id,"row":row})
