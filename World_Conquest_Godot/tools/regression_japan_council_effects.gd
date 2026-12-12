extends SceneTree
# Isolated presentation test. No native calls or campaign files.
class Host extends Control:
	signal day_advanced
	var state := {"date":{"year":1400,"month":1}}
	var waiting := false
	var actions: Array[Callable] = []
	func _after_day(_source: Object, fn: Callable) -> void:
		if waiting: actions.append(fn)
		else: fn.call()
	func finish_day() -> void:
		waiting = false
		for action in actions: action.call()
		actions.clear()

class Pane extends "res://ui/japan_council_effects.gd":
	var calls := 0
	var payload := {}
	func _clan() -> Dictionary:
		calls += 1
		return payload

var host := Host.new()
var panel := Pane.new()
var failures := 0
var checks := 0

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		push_error(label)

func _seat(role: String, person_name: String, age: int, skills: Array, values: Array, note: String) -> Dictionary:
	var p := {"name":person_name,"id":person_name,"age":age,"provenance":"generated",
		"sex":"female" if role == "Consort" else "male","roles":["advisor"] if role in ["Regent","Steward","Negotiator","Quartermaster"] else [role.to_lower()],
		"skills":{"administrative":skills[0],"diplomatic":skills[1],"military":skills[2]}}
	var row := {"person":p,"role":role,"note":note,"active":not values.is_empty()}
	for i in values.size(): row[["income","trade","upkeep","decay"][i]] = values[i]
	return row

func _fixture() -> Dictionary:
	return {"dynasty":"Ashikaga","council":{"totals":{"income":1.8,"trade":1.4,"upkeep":-4.9,"decay":0.32},
		"members":[
			_seat("Ruler","Ashikaga Kiyomitsu",12,[3,4,0],[],"The regent governs until age 16."),
			_seat("Regent","Arai Kiyotomo",51,[5,4,5],[3,1,-3,0.05],"Governs at full influence in place of the minor."),
			_seat("Consort","Shiba Chiyo",34,[2,5,0],[-0.6,0.8,1.8,0.04],"Shares court duties at 40% influence."),
			_seat("Heir","Ashikaga Yoshiie",18,[1,1,2],[-0.6,-0.4,0.3,-0.02],"Assists the council at 20% influence."),
			_seat("Steward","Arai Kiyotomo",51,[5,4,5],[],"Specialist duties suspended while governing."),
			_seat("Negotiator","Mizuno Katsuie",53,[2,4,4],[0,0,0,0.25],"Removes 0.05 infamy plus 0.05 per DIP."),
			_seat("Quartermaster","Sakai Yoshimasa",49,[1,3,3],[0,0,-4,0],"Cuts army upkeep by 1% plus 1% per MIL.")]}}

func _settle() -> void:
	for frame in 5: await process_frame

func _run() -> void:
	root.add_child(host)
	host.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	panel.hide()
	host.add_child(panel)
	panel.position = Vector2(150,160)
	panel.size = Vector2(1000,490)
	panel.payload = _fixture()
	panel.configure(host)
	check(panel.calls == 0,"Hidden pane avoids calls")
	panel.show()
	await _settle()
	check(panel.calls == 1,"First reveal")
	var content := panel.content
	var total := content.get_child(1)
	check(total.find_child("Income",true,false).text == "+1.8%","Income")
	check(total.find_child("Decay",true,false).text == "+0.32/mo","Infamy per month")
	check(total.find_child("Upkeep",true,false).get_theme_color("font_color") == panel.GOOD,"Reduced upkeep helps")
	for i in 7:
		var row := content.get_child(i+2)
		var portrait := row.get_child(0).get_child(0).get_child(0)
		check(portrait.texture is AtlasTexture,"Member portrait")
		check(portrait.tooltip_text.contains(panel.payload.council.members[i].note),"Native reason")
		for stat in ["Income","Trade","Upkeep","Decay"]:
			var cell := row.find_child(stat,true,false)
			check(absf(cell.global_position.x-total.find_child(stat,true,false).global_position.x)<1.0,"Aligned metric "+stat)
			if i in [0,4]: check(cell.text == "—","Suspended member has no effects")
	check(content.get_child(4).find_child("Upkeep",true,false).get_theme_color("font_color") == panel.BAD,"Higher upkeep hurts")
	check(content.get_child(3).find_child("Income",true,false).text == "+3%","Whole percent")
	check(panel.get_combined_minimum_size().y <= 490,"Seven members fit in the viewport")
	check(panel.get_combined_minimum_size().x <= 888,"Compact layout fits existing household")
	if "--capture" in OS.get_cmdline_user_args():
		await RenderingServer.frame_post_draw
		var image := root.get_texture().get_image()
		check(image.save_png("user://council.png") == OK,"Captured screenshot")
	host.day_advanced.emit()
	check(panel.calls == 1,"Daily tick does not query native")
	host.waiting = true
	host.state.date.month = 2
	host.day_advanced.emit()
	host.day_advanced.emit()
	check(host.actions.size() == 1 and panel.calls == 1,"Waiting for a single monthly refresh")
	host.finish_day()
	check(panel.calls == 2,"Monthly refresh")
	panel.hide()
	host.state.date.month = 3
	host.day_advanced.emit()
	check(panel.calls == 2,"Hidden month")
	panel.payload = {"message":"No active household."}
	panel.show()
	await _settle()
	check(panel.calls == 3 and content.get_child_count() == 1,"No stale figures after roster loss")
	print("Japan council ",checks," checks, ",failures," failures. ",OS.get_user_data_dir())
	quit(1 if failures else 0)
