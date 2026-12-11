extends TabContainer
const Native=preload("res://ui/native_campaign.gd")
const Gate=preload("res://ui/value_requirements.gd")
class Branch extends Control:
	var links: Array=[]
	func _draw() -> void:
		for link: Array in links:
			draw_line(link[0],link[1],Color("#a39171"),2,true)
			var p: Vector2=link[1];draw_colored_polygon(PackedVector2Array([p,p+Vector2(-7,-5),p+Vector2(-7,5)]),Color("#a39171"))
func configure(app: Control) -> void:
	custom_minimum_size=Vector2(580,360)
	var info:=Native.invoke("country");var c: Dictionary=info.country;var techs: Array=app.rule_data.content_rules.get("technologies",[])
	var depths: Dictionary={}
	for pass_index in range(techs.size()+1):
		for tech: Dictionary in techs:
			var level:=0
			for previous: String in tech.get("prerequisites",[]):level=maxi(level,int(depths.get(previous,0))+1)
			depths[tech.id]=level
	for title: String in ["Economy","Military","Governance"]:
		var scroll:=ScrollContainer.new();scroll.name=title;add_child(scroll)
		var board:=Branch.new();board.custom_minimum_size=Vector2(800,280);scroll.add_child(board)
		var positions: Dictionary={};var rows: Dictionary={}
		for tech: Dictionary in techs:
			if tech.get("tree")!=title:continue
			var depth:=int(depths.get(tech.id,0));var row:=int(rows.get(depth,0));rows[depth]=row+1
			var button: Button=app._button(board,str(tech.name),func():await app._act("research",{"technology":tech.id}))
			button.position=Vector2(24+depth*250,28+row*100);button.size=Vector2(220,64);positions[tech.id]=button.position
			var done: bool=tech.id in c.get("technologies",[]);var ready: bool=Gate.allowed(c,tech)
			for previous: String in tech.get("prerequisites",[]):ready=ready and previous in c.get("technologies",[])
			button.disabled=done or not ready;button.text+=("\nResearched" if done else "\n%d gold (base)" % tech.get("cost",0))
			button.tooltip_text="Requirements: %s\nMonthly income: +%s gold. Recruitment discount: +%s gold/unit." % [", ".join(tech.get("prerequisites",[])),tech.get("income_bonus",0),tech.get("recruitment_discount",0)]+Gate.describe(tech,info.rules.axes)
		for tech: Dictionary in techs:
			if not positions.has(tech.id):continue
			for previous: String in tech.get("prerequisites",[]):
				if positions.has(previous):board.links.append([positions[previous]+Vector2(220,32),positions[tech.id]+Vector2(0,32)])
		board.queue_redraw()
