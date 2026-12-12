extends SceneTree
# Runs against the real C++ campaign. All changes remain in the in-memory fixture.
const Native = preload("res://ui/native_campaign.gd")
const Save = preload("res://tools/native_save_fixture.gd")
var rules := {}
var checks := 0
var failed := 0

func _initialize() -> void:
	verify.call_deferred()

func check(ok:bool,msg:String) -> void:
	checks+=1
	if not ok:
		printerr("FAIL ",msg)
		failed+=1

func restore(world:Dictionary) -> Dictionary:
	var request:=rules.duplicate()
	request.save_json=Save.encode(world)
	var snapshot:=Native.invoke("load",request)
	check(snapshot.get("ok",false),"Load " + snapshot.get("message",""))
	return snapshot

func tick(days:int) -> Dictionary:
	var state:=Native.invoke("snapshot")
	var target:=int(state.day)+days
	for n in 64:
		if int(state.day)==target:break
		if not state.get("events",[]).is_empty():
			Native.invoke("event",{"option":0})
			state=Native.invoke("snapshot")
			continue
		state=Native.invoke("advance",{"days":mini(target-int(state.day),120)})
		if not state.get("ok",false):break
	check(state.get("day",0)==target,"Reached day %d" % target)
	return state

func verify() -> void:
	rules=Native.rules()
	rules.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/map.json")
	rules.country="JASH"
	rules.seed=235
	rules.event_rules_json=JSON.stringify({"global_events":[],"player_events":[],"secret_objectives":[]})
	var started:=Native.invoke("start",rules)
	if not started.get("ok",false):
		printerr(started.get("message","start error"))
		quit(1)
		return
	var initial:Dictionary=Native.invoke("save").state
	var capital:String=initial.countries.JASH.capital
	var info:=Native.invoke("japan_research")
	check(info.entries.size()==120 and info.monthly_base==175,"Full tech catalog and base points")
	check(info.nobility_pct==10 and info.academy_pct==0,"Noble contribution at start")
	check(not Native.invoke("recruit",{"province":capital,"unit":"Matchlock"}).ok,"No early recruitment")
	check(not Native.invoke("research",{"technology":"JP_MIL_07"}).ok,"Year gate")
	var quote:=Native.invoke("inspect",{"province":capital,"building_previews":true})
	var spec:Dictionary=quote.building_previews.Academy
	check(not spec.can_build and spec.cost>=1200 and spec.days==360 and is_equal_approx(spec.upkeep,5.),"Expensive academy preview %s"%spec)
	var original:Dictionary=initial.duplicate(true)
	original.erase("jp_research_month")
	for c:Dictionary in original.countries.values():
		c.erase("jp_research")
		c.erase("jp_tech_effects")
	original.countries.JASH.treasury=5000
	original.military.ai_war_enabled=false
	original.military.ai_enabled=false
	original.events.pending=[]
	var loaded:=restore(original)
	if not loaded.get("ok",false):
		quit(1)
		return
	check(Native.invoke("japan_research").points==0,"Legacy campaign initializes research")
	var build:={"province":capital,"building":"Academy"}
	var order:=Native.invoke("build",build)
	check(order.ok,"Starts academy %s"%order)
	check(not Native.invoke("build",build).ok,"Prevent duplicate queue")
	check(Native.invoke("research",{"technology":"JP_MIL_01","sponsor":"clan"}).ok,"Start funded project")
	check(is_equal_approx(Native.invoke("japan_research").monthly_points,210.),"Nobles + sponsor")
	tick(30)
	var progress:=Native.invoke("japan_research")
	check(progress.progress.get("JP_MIL_01",0)>0,"January settlement")
	var w:Dictionary=Native.invoke("save").state
	restore(w)
	check(Native.invoke("japan_research").progress==progress.progress,"Research survives save")
	tick(329)
	check(Native.invoke("japan_research").academy_pct==0,"No premature academy credit")
	tick(1)
	info=Native.invoke("japan_research")
	check(info.academy_levels==1 and info.academy_pct==10,"Academy contributes on completion")
	check(not Native.invoke("build",build).ok,"Single academy per province")
	check("JP_MIL_01" in info.known,"First technology finished")
	print("After 360 days ",info.monthly_points," points/month, ",info.academy_levels," academy, ",info.known)
	var late:Dictionary=original.duplicate(true)
	late.day=73050
	late.erase("hud_monthly")
	late.provinces[capital].buildings["Temple School"]=1
	late.provinces[capital].buildings.Library=1
	late.provinces[capital].buildings["Printing House"]=1
	late.provinces[capital].buildings.Gunsmith=1
	late.countries.JASH.technologies=[]
	late.countries.JASH.jp_research={"active":"","progress":{},"points":520000,"sponsor":"clan"}
	if not restore(late).get("ok",false):
		quit(1)
		return
	for item:Dictionary in info.entries:
		if item.type=="technology" and item.category=="military":
			var result:=Native.invoke("research",{"technology":item.id,"sponsor":"clan"})
			check(result.ok,item.id+" "+result.get("message",""))
	var snapshot:=Native.invoke("snapshot")
	check(Native.invoke("japan_research").school_points==10,"School points")
	check(snapshot.military.matchlocks_unlocked,"Technology grants unit")
	check(snapshot.military.recruitment_prices.infantry.gold<started.military.recruitment_prices.infantry.gold,"Recruitment cost bonus")
	var hire:=Native.invoke("recruit",{"province":capital,"unit":"Matchlock"})
	check(hire.ok,"Recruitment unlocked %s" % hire)
	tick(45)
	var final:Dictionary=Native.invoke("save").state
	var trained:=false
	for a:Dictionary in final.military.armies.values():
		if a.owner=="JASH" and a.composition.get("matchlock",0)>0:trained=true
	check(trained,"A new regiment is present in the army")
	var result:=restore(final)
	check(result.military.matchlocks_unlocked,"Unit unlock saved")
	var restored:Dictionary=Native.invoke("save").state
	var present:=false
	for a:Dictionary in restored.military.armies.values():
		if a.owner=="JASH" and a.composition.get("matchlock",0)>0:present=true
	check(present,"Trained regiment survived save and load")
	print("Campaign research integration ",checks," checks, ",failed," failures")
	quit(0 if failed==0 else 1)
