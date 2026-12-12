extends RefCounted
static func open(app: Control, dynasty: String) -> void:
	var response := preload("res://ui/native_campaign.gd").invoke("dynasty",{"dynasty":dynasty})
	if app.map_catalog.get("id","") == "japan_1400":
		var clan_body: VBoxContainer = app._dialog("Dynasties")
		clan_body.name = "DynastyWindowContent"
		var tree := preload("res://ui/japan_family_graph.gd").new()
		tree.name = "FamilyGraph"
		clan_body.add_child(tree)
		tree.setup(app,dynasty,response.get("persons",{}))
		app.PopupLayout.show_body(clan_body)
		return
	var body: VBoxContainer=app._dialog("Dynasty - "+dynasty)
	body.name="DynastyWindowContent"
	app._label(body,"Gold: parent / child. Blue: spouse (dashed links are former spouses).\nHistorical, imported and simulated records are distinguished by tooltip.")
	var scroll:=ScrollContainer.new(); scroll.custom_minimum_size=Vector2(940,380); body.add_child(scroll)
	var graph:=preload("res://ui/family_graph.gd").new(); graph.name="FamilyGraph"; graph.app=app;graph.dynasty=dynasty; scroll.add_child(graph); graph.configure(response.get("persons",{}))
	app.PopupLayout.show_body(body)
