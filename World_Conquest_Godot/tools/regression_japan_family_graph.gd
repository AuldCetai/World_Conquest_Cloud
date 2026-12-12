extends SceneTree
# Standalone mock. No native state, user campaigns or live profiles are required.
const Graph = preload("res://ui/japan_family_graph.gd")
const Layout = preload("res://ui/popup_layout.gd")
const Entry = preload("res://ui/dynasty_window.gd")
var graph: Graph
var checks := 0
var failures := 0

func _initialize() -> void:
	_run.call_deferred()

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		push_error(label)

func person(id: String, role: String, age: int, female := false) -> Dictionary:
	return {"id":id,"name":"Ashikaga "+id,"sex":"female" if female else "male","age":age,
		"birth_year":1400-age,"birth_precision":"estimated","roles":[role],"alive":true,
		"dynasty":"Ashikaga","branch":"JASH","parents":[],"provenance":"generated",
		"skills":{"administrative":6,"diplomatic":3,"military":4}}

func _settle() -> void:
	for frame in 4: await process_frame

func _capture(file: String) -> void:
	await _settle()
	if not "--capture" in OS.get_cmdline_user_args(): return
	await RenderingServer.frame_post_draw
	var image := root.get_texture().get_image()
	check(image.save_png("user://"+file+".png") == OK,"Captured "+file)

func _layout() -> void:
	var visible := Rect2(Vector2.ZERO,graph.board.size)
	for a: String in graph.boxes:
		check(visible.encloses(graph.boxes[a]),"Card stays inside the graph "+a)
		for b: String in graph.boxes:
			if a < b: check(not graph.boxes[a].intersects(graph.boxes[b]),"Overlapping cards "+a+" "+b)
		var card: Button = graph.board.get_node("Person_"+a)
		var image := card.get_child(0) as TextureRect
		check(image.texture != null and image.texture is AtlasTexture,"Cropped portrait "+a)
		check(card.tooltip_text.contains("ADM 6") and card.tooltip_text.contains("MIL 4"),"Biography "+a)

func _run() -> void:
	var state := {
		"Yoshi":person("Yoshi","ruler",36), "Aya":person("Aya","consort",35,true),
		"Chiyo":person("Chiyo","dowager",34,true),"Taka":person("Taka","retired_ruler",62),
		"Hana":person("Hana","relative",58,true),"Katsu":person("Katsu","cadet",66),
		"Yuki":person("Yuki","cadet",22,true)}
	state.Yoshi.parents = ["Taka","Hana"]
	state.Yoshi.adopted_by = "Katsu"
	state.Yoshi.partner = "Aya"
	state.Aya.partner = "Yoshi"
	state.Aya.dynasty = "Sakai"
	state.Yoshi.previous_partners = ["Chiyo"]
	state.Chiyo.alive = false
	state.Chiyo.death_year = 1399
	state.Taka.provenance = "authored_historical"
	for i in 12:
		var id := "Child%02d" % i
		var p := person(id,"child",16-i,i%2 == 1)
		if i == 1: p.adopted_by = "Yoshi"
		else: p.parents = ["Yoshi","Aya"]
		state[id] = p
	graph = Graph.new()
	root.add_child(graph)
	graph.setup(null,"Ashikaga",state)
	graph.size = graph.custom_minimum_size
	graph.position = ((root.get_visible_rect().size-graph.size)*0.5).round()
	await _capture("ashikaga")
	_layout()
	check(graph.selected == "Yoshi" and graph.branches.size() == 2,"Ruler, cadet branch")
	check(graph.edges.size() == 28 and graph.boxes.size() == 8,"One edge per tie and one page of relatives")
	check(graph.boxes.has("Child01") and graph.boxes.has("Katsu"),"Adopted child and adoptive parent")
	check(graph._bio("Chiyo").contains("Died at 34") and graph._bio("Taka").contains("Historical"),"Death and provenance")
	check(graph._bio("Yoshi").contains("Fictional") and not graph._bio("Yoshi").contains("mortality"),"Fictional and protected data")
	graph.board.get_node("PartnersNext").pressed.emit()
	check(graph.boxes.has("Chiyo") and not graph.boxes.has("Aya"),"Former spouse")
	graph.board.get_node("ChildrenPrevious").pressed.emit()
	check(graph.boxes.has("Child11"),"Last page")
	graph.board.get_node("Person_Child11").pressed.emit()
	check(graph.selected == "Child11" and graph.boxes.has("Yoshi"),"Refocus on a child")
	graph.back.pressed.emit()
	check(graph.selected == "Yoshi","Back through the tree")
	graph.search.text = "Yuki"
	graph.search.text_changed.emit("Yuki")
	check(graph.rows.size() == 1 and graph.rows.has("Yuki"),"Find a separate branch")
	graph.rows["Yuki"].select(0)
	check(graph.selected == "Yuki","Directory navigation")
	await _capture("cadet")
	graph.home.pressed.emit()
	check(graph.selected == "Yoshi" and graph.rows.size() == state.size(),"Return home outside the filter")
	state.Yoshi.monthly_death_chance = 0.012
	graph.configure(state)
	check(graph._bio("Yoshi").contains("1.200%"),"Developer mortality readout")
	graph.custom_minimum_size = Vector2(925,510)
	graph.size = graph.custom_minimum_size
	await _capture("compact")
	_layout()
	var popup := AcceptDialog.new()
	root.add_child(popup)
	var body := VBoxContainer.new()
	Layout.attach(popup,body)
	graph.reparent(body,false)
	Layout.show_body(body)
	await _settle()
	check(popup.visible and popup.size.x >= 925 and popup.size.y >= 510,"Campaign popup fits the family view")
	_layout()
	graph.configure({})
	check(graph.boxes.is_empty() and graph.rows.is_empty(),"An empty house opens safely")
	await _settle()
	popup.queue_free()
	print("Japanese family graph ",checks," checks, ",failures," failures. ",OS.get_user_data_dir())
	quit(1 if failures else 0)
