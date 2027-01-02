extends "res://tools/regression_frontier.gd"
func run() -> void:
	root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
	var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
	app._show_setup(app.scenarios[0].map);await settle()
	var picker=preload("res://ui/nation_picker.gd").new();var body=app._dialog("Nation atlas");body.add_child(picker)
	picker.configure(app,app.scenarios[0],app._setup_catalog);preload("res://ui/popup_layout.gd").show_body(body);await settle()
	await RenderingServer.frame_post_draw
	var suffix: String="after" if not picker.preview.is_empty() else "before"
	check(root.get_texture().get_image().save_png("res://reports/v303_atlas_"+suffix+".png")==OK,"Capture atlas "+suffix)
	print("ATLAS ",suffix," available=",picker.texture!=null and picker.picks!=null)
	quit(0)
