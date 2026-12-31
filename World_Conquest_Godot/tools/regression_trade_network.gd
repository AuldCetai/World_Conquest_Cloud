extends SceneTree
## Black-box Native.invoke regression. Fixtures are edited public save states;
## no native implementation helpers are called. Run from a development build
## or a portable package with its bundled engine and this test script.
const Native = preload("res://ui/native_campaign.gd")
var checks := 0
var failures: Array[String] = []
var output_dir := "user://trade_network_qa"
var results: Array[Dictionary] = []

func _initialize() -> void:
	for argument: String in OS.get_cmdline_user_args():
		if argument.begins_with("--qa-output="):
			output_dir = argument.trim_prefix("--qa-output=")
	DirAccess.make_dir_recursive_absolute(ProjectSettings.globalize_path(output_dir))
	run.call_deferred()

func check(value: bool, message: String) -> bool:
	checks += 1
	if not value:
		failures.append(message)
		printerr("FAIL ", message)
	return value

func ok(response: Dictionary, message: String) -> bool:
	return check(response.get("ok",false), message + ": " + str(response.get("message","")))

func near(a: float,b: float,tolerance := .011) -> bool:
	return absf(a-b)<=tolerance

func native_json(value: Variant) -> Variant:
	if value is float:
		return int(value) if is_finite(value) and value==floorf(value) and absf(value)<9007199254740992.0 else value
	if value is Dictionary:
		var result := {}
		for key: Variant in value: result[key]=native_json(value[key])
		return result
	if value is Array:
		var result: Array=[]
		for item: Variant in value: result.append(native_json(item))
		return result
	return value

func save_state() -> Dictionary:
	return Native.invoke("save").get("state",{})

func summary(ctx: Dictionary) -> Dictionary:
	return Native.invoke("snapshot").countries[ctx.player].agent_summary.merchant

func finance() -> Dictionary:
	return Native.invoke("finance",{"compact":true})

func policy(ctx: Dictionary, shares: Dictionary, hub := "") -> Dictionary:
	return Native.invoke("trade_policy",{"market":ctx.source if hub.is_empty() else hub,"manual":true,"shares":shares})

func load_fixture(ctx: Dictionary,world: Dictionary) -> bool:
	var copy: Dictionary=native_json(world)
	copy.people.rng_state=247123
	copy.world_systems.rng=244
	copy.events.rng=235
	copy.military.rng_state=235
	copy.military.current_day=copy.day
	var request: Dictionary=ctx.rules.duplicate(true)
	request.save_json=JSON.stringify({"format":"world-conquest-godot-1","state":copy})
	return ok(Native.invoke("load",request),ctx.scenario+" fixture restores")

func centre(world: Dictionary,hub: String) -> String:
	var value: Variant=world.market_centres[hub]
	return str(value) if value is String else str(value.get("province",value.get("centre","")))

func productive(province: Dictionary,population: int,farms: int) -> void:
	province.urban=2000
	province.rural=population-2000
	province.buildings={"Farm":farms,"Market":10}
	province.building_order=["Farm","Market"]
	province.base_authority=100
	province.authority=100
	province.authority_owner=province.owner
	province.authority_recovering=false
	province.weather_effects={"production":1.0}
	province.development_progress={"Agriculture":0,"Commerce":0,"Infrastructure":0}

func fixture(ctx: Dictionary,population: int) -> Dictionary:
	var world: Dictionary=ctx.base.duplicate(true)
	world.events.pending=[]
	world.actors.tasks={}
	world.military.armies={}
	world.military.garrisons={}
	world.military.wars={}
	world.military.ai_war_enabled=false
	for relation: Dictionary in world.military.relations.values(): relation.status="peace"
	world.nation.subjects={}
	world.initial_subjects={}
	for country: Dictionary in world.countries.values():
		country.erase("overlord")
		country.erase("subject_kind")
		country.recruitment_queue=[]
		country.budget.development=0
		country.budget.cultural=0
	for province: Dictionary in world.provinces.values():
		province.controller=province.owner
		province.weather_effects={"production":1.0}
		province.development_progress={"Agriculture":0,"Commerce":0,"Infrastructure":0}
		# Isolate the player's contribution to this source pool. Otherwise a
		# cent-level private share can legitimately round a 5% road uplift to0.
		if str(province.get("market",""))==ctx.source:
			province.buildings={}
		if province.owner==ctx.player and province.get("habitable",false):
			province.urban=0
			province.rural=0
			province.buildings={}
	world.building_projects={}
	var city: Dictionary=world.provinces[ctx.province]
	productive(city,population,130)
	world.countries[ctx.player].treasury=100000
	world.countries[ctx.player].agent_capacity.merchant=1
	world.countries[ctx.player].loans={}
	world.countries[ctx.player].inflation=0
	world.countries[ctx.player].corruption=0
	world.economy.preferences={}
	for hub: String in world.market_centres:
		world.economy.preferences[hub]={"owner":world.provinces[centre(world,hub)].owner,"manual":true,"shares":{}}
	world.economy_routes={}
	for target: String in [ctx.target,ctx.other]:
		world.economy_routes[ctx.source+">"+target]={"source":ctx.source,"target":target,"share":0,"direction_bonus":1.0,"transport_cost":0,"risk":0,"blocked":false}
	return world

func context(scenario: String) -> Dictionary:
	var path: String="res://data/scenarios/%s/map.json" % scenario
	var map := Native.read_json(path)
	var source: String={"japan_1400":"kyoto","world_1400":"london","north_america":"tenochtitlan"}[scenario]
	var province := centre(map,source)
	var player: String=map.provinces[province].owner
	var targets: Array[String]=[]
	for hub: String in map.market_centres:
		if hub!=source and map.provinces[centre(map,hub)].owner!=player: targets.append(hub)
	targets.sort()
	if scenario=="japan_1400": targets=["tosaminato","hakata"]
	var rules := Native.rules()
	rules.map_json=FileAccess.get_file_as_string(path)
	rules.country=player
	rules.seed=235
	rules.event_rules_json=JSON.stringify({"secret_objectives":[],"global_events":[],"player_events":[]})
	rules.trade_roads_json=FileAccess.get_file_as_string("res://data/content/trade_road_routes.json")
	# Normal production weather and a known positive directional margin isolate
	# route accounting from drought/snow, while all real map/market data remain.
	var systems := Native.read_json("res://data/content/world_systems.json")
	for weather: Dictionary in systems.weather_effects: weather.production=1.0
	rules.world_systems_rules_json=JSON.stringify(native_json(systems))
	var economy := Native.read_json("res://data/content/trade_type_1.json")
	if not economy.route_overrides.has(scenario): economy.route_overrides[scenario]={}
	for target: String in targets:
		economy.route_overrides[scenario][source+">"+target]={"direction_bonus":1.0,"transport_cost":0,"risk":0}
	rules.economy_rules_json=JSON.stringify(native_json(economy))
	var people := Native.read_json("res://data/content/country_governance.json")
	for band: Dictionary in people.people.mortality_bands: band.chance=0
	people.people.monthly_birth_chance=0
	rules.country_rules_json=JSON.stringify(native_json(people))
	if not ok(Native.invoke("start",rules),scenario+" starts real campaign"): return {}
	return {"scenario":scenario,"source":source,"target":targets[0],"other":targets[1],"province":province,"player":player,"rules":rules,"base":save_state()}

func run_market(ctx: Dictionary) -> void:
	print("Testing ",ctx.scenario)
	var world := fixture(ctx,149999)
	if not load_fixture(ctx,world): return
	var initial := finance()
	if not ok(initial,"finance endpoint") or not check(initial.market.has("candidates"),"new DLL supplies inactive route candidates"): return
	var key: String=ctx.source+">"+ctx.target
	check(initial.market.policies.has(ctx.source) and not initial.market.policies.has(ctx.target),"only own market seat has editable policy")
	check(not Native.invoke("trade_policy",{"market":ctx.target,"manual":true,"shares":{}}).get("ok",true),"foreign market policy is rejected")
	var candidate: Dictionary=initial.market.candidates[key]
	check(not candidate.active and candidate.forecast_requires_merchant and candidate.forecast_profit>0 and candidate.forecast_player_profit>0,"inactive route has conditional node/player forecast")
	check(int(summary(ctx).max)==1 and int(summary(ctx).population)==149999,"Base capacity has one merchant")
	if not ok(policy(ctx,{ctx.target:100}),"first manual route activates"): return
	var active := finance()
	check(active.market.forecast.routes[key].active and int(summary(ctx).routes)==1 and int(summary(ctx).available)==0,"one active route consumes exactly one merchant")
	check(active.market.candidates[ctx.source+">"+ctx.other].merchant_available,"switch forecast releases the old source allocation")
	check(not Native.invoke("agent_task",{"type":"market_attraction","target":ctx.province}).get("ok",true),"occupied route prevents simultaneous task at capacity1")
	if not ok(policy(ctx,{ctx.other:100}),"destination switch succeeds with zero free merchants"): return
	check(not finance().market.forecast.routes[key].active and int(summary(ctx).routes)==1,"switch releases old route and retains one occupied slot")
	var before: Dictionary=save_state().economy.preferences.duplicate(true)
	check(not policy(ctx,{ctx.target:50,ctx.other:50}).get("ok",true) and save_state().economy.preferences==before,"two routes over capacity reject atomically")
	ok(policy(ctx,{}),"manual all-off releases route")
	ok(Native.invoke("agent_task",{"type":"market_attraction","target":ctx.province}),"merchant task starts when route released")
	check(int(summary(ctx).tasks)==1 and int(summary(ctx).available)==0,"task uses the same merchant pool")
	check(not policy(ctx,{ctx.target:100}).get("ok",true),"task prevents route when no shared capacity remains")
	var tasks: Dictionary=save_state().actors.tasks
	for id: String in tasks:
		if tasks[id].owner==ctx.player: ok(Native.invoke("agent_task",{"action":"cancel","task":id}),"merchant task cancels")
	world=fixture(ctx,150000)
	if not load_fixture(ctx,world): return
	check(int(summary(ctx).max)==1 and int(summary(ctx).population)==150000,"Population increase does not add a merchant")
	world.countries[ctx.player].agent_capacity.merchant=2
	if not load_fixture(ctx,world):return
	check(int(summary(ctx).max)==2,"Explicit Agent Corps bonus adds a second merchant")
	ok(policy(ctx,{ctx.target:100}),"route occupies first slot")
	ok(Native.invoke("agent_task",{"type":"market_attraction","target":ctx.province}),"task simultaneously occupies second slot")
	check(int(summary(ctx).routes)==1 and int(summary(ctx).tasks)==1 and int(summary(ctx).available)==0,"one task plus one route exhaust exactly two shared slots")
	var raw := Native.invoke_raw("save")
	var restore: Dictionary=ctx.rules.duplicate(true)
	restore.save_json=raw
	ok(Native.invoke("load",restore),"raw campaign save/load restores route and task")
	check(int(summary(ctx).routes)==1 and int(summary(ctx).tasks)==1,"restored assignments still share capacity")
	world=save_state()
	world.countries[ctx.player].agent_capacity.merchant=1
	if load_fixture(ctx,world):
		check(int(summary(ctx).max)==1 and int(summary(ctx).tasks)==1 and int(summary(ctx).routes)==0,"Explicit capacity loss preserves task and pauses over-cap route")
		check(save_state().economy.preferences[ctx.source].shares[ctx.target]==100,"capacity loss preserves the player's saved route policy")
	if ctx.scenario!="japan_1400":
		check(finance().market.candidates.values().all(func(row): return float(row.get("road_bonus_rate",0))==0),"map without physical road data never receives phantom bonus")
	results.append({"scenario":ctx.scenario,"source":ctx.source,"population_independent":[149999,150000]})

func run_road_cash(ctx: Dictionary) -> void:
	var adapter: Dictionary = Native.read_json("res://data/content/trade_road_routes.json").maps.japan_1400.routes["kyoto|tosaminato"]
	var largest := ""
	for pid: String in adapter.province_lengths:
		if largest.is_empty() or adapter.province_lengths[pid]>adapter.province_lengths[largest]: largest=pid
	var cases: Array[Dictionary]=[]
	for phase: int in range(3):
		var world := fixture(ctx,150000)
		world.day=31
		world.date={"year":1400,"month":1,"day":31}
		world.erase("hud_monthly")
		world.economy.month=null
		world.economy.paid=[]
		world.economy.frozen={}
		for pid: String in adapter.province_lengths:
			world.provinces[pid].development={"Agriculture":0,"Commerce":0,"Infrastructure":6 if phase==2 or phase==1 and pid==largest else 5}
		if not load_fixture(ctx,world): return
		if not ok(policy(ctx,{ctx.target:100}),"cash fixture route active"): return
		var planned: Dictionary=finance().market.forecast.routes[ctx.source+">"+ctx.target]
		var fraction: float=0 if phase==0 else 1 if phase==2 else float(adapter.province_lengths[largest])/float(adapter.total_length)
		var rate: float=0 if phase==0 else .01+.04*fraction
		check(planned.road_available and near(planned.road_paved_fraction,fraction,.00000001) and near(planned.road_bonus_rate,rate,.00000001),"same physical route has expected0/partial/5percent length-weighted bonus")
		check(planned.active and planned.player_profit>0,"cash fixture has actual profitable active export")
		var before: float=save_state().countries[ctx.player].treasury
		var advanced := Native.invoke("advance",{"days":1,"compact_snapshot":true})
		if not ok(advanced,"actual month boundary settles the next unfrozen month"): return
		var after := save_state()
		var report: Dictionary=after.countries[ctx.player].last_economy_report
		var actual: Dictionary=finance().market.forecast.routes[ctx.source+">"+ctx.target]
		check(int(after.day)==32 and near(float(after.countries[ctx.player].treasury)-before,float(report.net)),"real treasury delta equals the collected monthly ledger")
		check(near(float(report.trade),float(actual.player_profit)),"cash ledger includes current player trade profit and its road increment")
		check(phase==0 and near(actual.player_road_bonus_income,0) or phase>0 and actual.player_road_bonus_income>0,"road bonus reaches actual active route income")
		cases.append({"phase":phase,"fraction":fraction,"rate":rate,"trade":report.trade,"net":report.net,"bonus_income":actual.player_road_bonus_income,"planned":planned,"actual":actual})
	if cases.size()==3:
		check(cases[0].trade<cases[1].trade and cases[1].trade<cases[2].trade,"paid trade increases from0 through partial to full paved route")
		results.append({"road_cash":cases})

func run_shared_hubs(ctx: Dictionary) -> void:
	var copy: Dictionary=ctx.duplicate(true)
	var world := fixture(copy,149999)
	var second := centre(world,copy.other)
	world.provinces[second].owner=copy.player
	world.provinces[second].controller=copy.player
	for province: Dictionary in world.provinces.values():
		if province.owner==copy.player and province.get("habitable",false):
			province.urban=0
			province.rural=0
			province.buildings={}
	productive(world.provinces[copy.province],75000,60)
	productive(world.provinces[second],74999,60)
	world.provinces[second].buildings.Courthouse=1
	world.provinces[second].building_order.append("Courthouse")
	world.provinces[second].development.Infrastructure=5
	world.economy.preferences[copy.other]={"owner":copy.player,"manual":true,"shares":{}}
	world.economy_routes[copy.other+">"+copy.target]={"source":copy.other,"target":copy.target,"share":0,"direction_bonus":1.0,"transport_cost":0,"risk":0,"blocked":false}
	var config: Dictionary=JSON.parse_string(copy.rules.economy_rules_json)
	config.route_overrides[copy.scenario][copy.other+">"+copy.target]={"direction_bonus":1.0,"transport_cost":0,"risk":0}
	copy.rules.economy_rules_json=JSON.stringify(native_json(config))
	if not load_fixture(copy,world): return
	check(int(summary(copy).max)==1 and finance().market.policies.has(copy.other),"two own market seats still share one country merchant")
	if not ok(policy(copy,{copy.target:100}),"first own hub reserves shared slot"): return
	var before: Dictionary=save_state().economy.preferences.duplicate(true)
	check(not policy(copy,{copy.target:100},copy.other).get("ok",true) and save_state().economy.preferences==before,"second own hub cannot reuse already-reserved country merchant")
	ok(policy(copy,{}),"first hub releases country merchant")
	ok(policy(copy,{copy.target:100},copy.other),"released merchant activates a route from the second own hub")
	check(int(summary(copy).routes)==1 and finance().market.forecast.routes[copy.other+">"+copy.target].active,"shared capacity follows actual active route across hubs")

func run() -> void:
	var japan: Dictionary={}
	for scenario: String in ["japan_1400","world_1400","north_america"]:
		var ctx := context(scenario)
		if ctx.is_empty(): continue
		run_market(ctx)
		if scenario=="japan_1400": japan=ctx
	if not japan.is_empty():
		run_shared_hubs(japan)
		run_road_cash(japan)
	var report := {"ok":failures.is_empty(),"checks":checks,"failures":failures,"results":results,"dll_sha256":FileAccess.get_sha256("res://bin/world_conquest.dll")}
	var file := FileAccess.open(output_dir.path_join("trade-network-qa.json"),FileAccess.WRITE)
	if file!=null: file.store_string(JSON.stringify(report,"\t"))
	print("%s %d Native trade-network checks" % ["PASS" if failures.is_empty() else "FAIL",checks])
	quit(0 if failures.is_empty() else 1)
