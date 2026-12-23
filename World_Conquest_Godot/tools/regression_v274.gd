extends SceneTree
const Native=preload("res://ui/native_campaign.gd")
const Gate=preload("res://ui/value_requirements.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func run() -> void:
	var rules:=Native.rules()
	rules.map_json=FileAccess.get_file_as_string("res://data/scenarios/japan_1400/campaign_frontier.json")
	rules.map_path="res://data/scenarios/japan_1400/campaign_frontier.json"
	rules.country="JASH";rules.seed=235
	check(Native.invoke("start",rules).get("ok",false),"Start with current rules")
	if failures:quit(1);return
	var saved:=Native.invoke("save")
	var decisions: Dictionary=Native.read_json("res://data/content/country_governance.json").decisions
	var governments: Array=[]
	for id: String in decisions:
		if decisions[id].has("government"):governments.append(id)
	check(governments.size()==4 and not decisions.has("government_merchant_republic") and not decisions.has("government_military_dictatorship"),"Exactly four basic government decisions")
	for id: String in governments:
		var spec: Dictionary=decisions[id]
		check(spec.requires_values.size()==3 and spec.gold==100 and spec.prestige==20,"Three Values and retained costs: "+id)
		for axis: String in spec.requires_values:
			var values: Dictionary=spec.requires_values.duplicate()
			check(absi(values[axis])==4,"Tier 4: "+axis)
			values[axis]=signi(values[axis])*3
			check(not Gate.allowed({"values":values},spec),"Tier 3 rejected: "+axis)
			values[axis]=-int(spec.requires_values[axis])
			check(not Gate.allowed({"values":values},spec),"Opposite rejected: "+axis)
	rules.save_json=Native.invoke_raw("save")
	check(Native.invoke("load",rules).get("ok",false),"Unmodified v273 campaign save round-trips with v274 rules")
	check(Native.invoke("actors").get("decisions",{}).size()==decisions.size(),"Loaded campaign uses updated decision catalog")
	print("v274 decisions: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
