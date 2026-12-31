extends SceneTree
## Pixel coverage of the surveyed Ming wall. Use Godot with a real renderer,
## --script res://tools/regression_wall_pixels.gd -- --smoke
const Layer = preload("res://map/ming_heritage.gd")
const SIZE := Vector2i(1280,768)
var vp := SubViewport.new()
var chart := WCMapData.new()
var wall := Layer.new()
var errors := 0
var images := 0

func _initialize() -> void:
	if DisplayServer.get_name()=="headless" or "--smoke" not in OS.get_cmdline_user_args():
		quit(2)
		return
	run.call_deferred()

func verify(ok: bool, label: String) -> void:
	if not ok:
		errors+=1
		printerr("FAIL ",label)

func show_year(year: int) -> void:
	var ratings: Dictionary={}
	for pid: String in chart.provinces:
		if not chart.provinces[pid].has("ming_wall"):continue
		var m: Dictionary=chart.provinces[pid].ming_wall
		var level:=3 if year>=1567 else 2 if year>=1522 else 1 if year>=1465 or (year>=1436 and m.name=="Liaoxi Watch") else 0
		ratings[pid]=mini(int(m.strength),level)+int(m.gate)
		chart.visibility[pid]=2
	wall.apply_state({"date":{"year":year},"ming_wall_ratings":ratings})

func render(shift: Vector2, z: float) -> Image:
	wall.position=shift
	wall.scale=Vector2.ONE*z
	wall.set_camera(z,shift,Vector2(SIZE),"Political")
	# Static texture only. Patrolling soldiers, flags and fire move over time.
	wall._live.hide()
	wall.set_process(false)
	vp.render_target_update_mode=SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	images+=1
	return vp.get_texture().get_image()

func solid(pic: Image, where: Vector2) -> bool:
	return pic.get_pixelv(Vector2i(where)).a>.75

func sweep(year: int,z: float) -> void:
	show_year(year)
	var gaps:=0
	var strips:=0
	var sampled:=0
	var joints:=0
	var broken:=0
	var towers:=0
	var missing:=0
	var half:=Vector2(SIZE)*.5
	var rect:=Rect2(Vector2(24,24),Vector2(SIZE)-Vector2(48,48))
	for span: Dictionary in wall._areas:
		if year==1436 and span.name!="Liaoxi Watch":continue
		strips+=1
		var pts:=PackedVector2Array()
		for q: Array in span.path:pts.append(Vector2(q[0],q[1]))
		var stop:=0
		var pic: Image
		var shift:=Vector2.ZERO
		for i in range(1,pts.size()):
			if i>stop:
				stop=i
				var bounds:=Rect2(pts[i-1],Vector2.ZERO).expand(pts[i])
				while stop+1<pts.size():
					var next:=bounds.expand(pts[stop+1])
					if next.size.x*z>rect.size.x or next.size.y*z>rect.size.y:break
					bounds=next
					stop+=1
				shift=(half-bounds.get_center()*z).round()
				pic=await render(shift,z)
			var n:=ceili(pts[i-1].distance_to(pts[i])*z*1.25)
			for k in n:
				var p:=pts[i-1].lerp(pts[i],(float(k)+.5)/float(n))
				# Open stroke endpoints have antialiased caps.
				if p.distance_to(pts[0])*z<2 or p.distance_to(pts[-1])*z<2:continue
				sampled+=1
				if not solid(pic,p*z+shift):gaps+=1
		# Audit the exact district vertices and tower centers as well.
		for i in range(1,span.sections.size()):
			var p:Vector2=span.sections[i].line[0]
			if not rect.has_point(p*z+shift):
				shift=(half-p*z).round()
				pic=await render(shift,z)
			joints+=1
			if not solid(pic,p*z+shift):broken+=1
		for t:Dictionary in span.towers:
			var p:=Vector2(t.at[0],t.at[1])
			if not rect.has_point(p*z+shift):
				shift=(half-p*z).round()
				pic=await render(shift,z)
			towers+=1
			if not solid(pic,p*z+shift):missing+=1
	print("Year ",year," zoom ",z," strips ",strips," joints ",joints," blank joints ",broken," towers ",towers," missing ",missing," samples ",sampled," blanks ",gaps)
	verify(strips==(2 if year==1436 else 33) and joints==(6 if year==1436 else 90),"Survey coverage")
	verify(broken==0 and gaps==0 and missing==0,"Continuous active curtain "+str(year)+" at "+str(z))

func pan() -> void:
	show_year(1567)
	var changed:=0
	var runs:=0
	var z:=12.
	var scroll:=384
	for span: Dictionary in wall._areas:
		var mid: Array=span.path[span.path.size()/2]
		var at:=Vector2(mid[0],mid[1])
		var shift:=(Vector2(SIZE)*.5-at*z).round()
		wall._frame=Rect2()
		var one:=await render(shift,z)
		var two:=await render(shift+Vector2(scroll,0),z)
		var a:=one.get_region(Rect2i(24,24,SIZE.x-scroll-48,SIZE.y-48))
		var b:=two.get_region(Rect2i(scroll+24,24,SIZE.x-scroll-48,SIZE.y-48))
		runs+=1
		if a.get_data()!=b.get_data():
			var mismatch:=0
			for i in a.get_width():
				for j in a.get_height():
					var c:=a.get_pixel(i,j)
					var d:=b.get_pixel(i,j)
					if absf(c.r-d.r)*minf(c.a,d.a)>.08 or absf(c.a-d.a)>.08:mismatch+=1
			if mismatch>8:changed+=1
	print("Pan tests ",runs," moving textures ",changed)
	verify(changed==0,"Surface details stay in world coordinates")

func interruptions() -> void:
	show_year(1567)
	var midpoint:=Vector2(SIZE)*.5
	var covered:=0
	var last:Dictionary={}
	var cuts:=0
	var full:Dictionary=wall.wall_ratings.duplicate()
	for span:Dictionary in wall._areas:
		# A town, a fort or a river separates adjacent strokes in one sector.
		if last.get("name","")==span.name:
			var a:Array=last.path[-1]
			var b:Array=span.path[0]
			var gap:=Vector2(a[0]+b[0],a[1]+b[1])*.5
			var pic:=await render(midpoint-gap*24.,24.)
			if solid(pic,midpoint):covered+=1
			cuts+=1
		last=span
	print("Terrain breaks ",cuts," covered ",covered)
	verify(cuts==19 and covered==0,"Preserved all surveyed interruptions")
	# Hide each tower-bearing province in turn. Its post must disappear
	# while other districts on both sides are still allowed to draw.
	var probes:=0
	var leaked:=0
	var reduced:=full.duplicate()
	for id: String in wall._early_posts:
		var t: Dictionary=wall._early_posts[id]
		var at:=Vector2(t.at[0],t.at[1])
		reduced.erase(id)
		wall.apply_state({"ming_wall_ratings":reduced})
		var pic:=await render(midpoint-at*24.,24.)
		if solid(pic,midpoint):leaked+=1
		probes+=1
		reduced[id]=full[id]
		wall.apply_state({"ming_wall_ratings":reduced})
	print("Inactive districts ",probes," showing wall ",leaked)
	verify(probes==87 and leaked==0,"Do not connect through disabled districts")

func run() -> void:
	if not chart.load_files("res://data/scenarios/japan_1400/campaign_frontier.json","res://data/scenarios/japan_1400/polygons_current.json",false):
		quit(2)
		return
	Engine.max_fps=0
	DisplayServer.window_set_vsync_mode(DisplayServer.VSYNC_DISABLED)
	vp.size=SIZE
	vp.transparent_bg=true
	vp.disable_3d=true
	root.add_child(vp)
	vp.add_child(wall)
	wall.configure(chart)
	wall._tiles.clear()
	show_year(1400)
	for name: String in wall.gates:
		var g:Dictionary=wall.gates[name]
		var p:=Vector2(g.at[0],g.at[1])
		var center:=Vector2(SIZE)*.5
		var pic:=await render(center-p*24.,24.)
		verify(solid(pic,center) and wall._patrols.is_empty(),"Opening gate "+name)
	for year in [1436,1465,1522,1567]:await sweep(year,24.)
	await sweep(1567,5.)
	await pan()
	await interruptions()
	show_year(1567)
	var disabled:=wall.wall_ratings.duplicate()
	disabled.clear()
	wall.apply_state({"ming_wall_ratings":disabled})
	var gate:Dictionary=wall.gates["Juyong Pass"]
	var c:=Vector2(SIZE)*.5
	var off:=await render(c-Vector2(gate.at[0],gate.at[1])*24.,24.)
	verify(not solid(off,c) and wall._patrols.is_empty() and wall._towers.is_empty(),"Hidden gate and inactive section")
	print("Wall render captures ",images," failures ",errors)
	quit(1 if errors else 0)
