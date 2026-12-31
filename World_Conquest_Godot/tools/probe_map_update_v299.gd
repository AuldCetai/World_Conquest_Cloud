extends "res://tools/regression_frontier.gd"
func run() -> void:
 root.set_disable_input(true);root.size=Vector2i(1420,900);root.content_scale_size=root.size
 var before:=not "--after" in OS.get_cmdline_user_args()
 var catalog:Dictionary=Native.read_json("C:/Riski/.tools/v299_before/campaign_frontier.json") if before else {}
 var view=load("res://map/WorldMap.tscn").instantiate();root.add_child(view);view.set_anchors_preset(Control.PRESET_TOP_LEFT);view.size=Vector2(1420,900)
 var candidate=load("res://map/map_data.gd").new()
 check(candidate.load_files("res://data/scenarios/japan_1400/campaign_frontier.json","res://data/scenarios/japan_1400/polygons_current.json",true,catalog),"Current map loads with unchanged shared borders")
 if failures:printerr(candidate.errors);quit(1);return
 view.install_scenario(candidate);view.set_weather_enabled(false);view.set_visual_effects_enabled(false)
 for id:String in view.data.provinces:view.data.visibility[id]=2
 view.set_map_mode("Trade goods");view.focus_province("JPN-000995",5.0);await settle()
 await RenderingServer.frame_post_draw
 root.get_texture().get_image().save_png("res://reports/v299_coal_"+("before" if before else "after")+".png")
 print("Coal comparison complete; ",view.border_layer.segment_count()," unchanged border segments");quit(0)
