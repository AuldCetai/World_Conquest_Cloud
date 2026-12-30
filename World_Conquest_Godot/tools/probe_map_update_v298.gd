extends "res://tools/regression_frontier.gd"
func run() -> void:
 root.set_disable_input(true);root.size=Vector2i(1420,900);root.content_scale_size=root.size
 var before:=not "--after" in OS.get_cmdline_user_args()
 var catalog:Dictionary=Native.read_json("C:/Riski/.tools/v298_before/campaign_frontier.json") if before else {}
 var view=load("res://map/WorldMap.tscn").instantiate();root.add_child(view);view.set_anchors_preset(Control.PRESET_TOP_LEFT);view.size=Vector2(1420,900)
 var candidate=load("res://map/map_data.gd").new();candidate.use_shared_border_cache=not before
 var begin:=Time.get_ticks_msec()
 check(candidate.load_files("res://data/scenarios/japan_1400/campaign_frontier.json","res://data/scenarios/japan_1400/polygons_current.json",true,catalog),"Maintained map evidence loads")
 if failures:printerr(candidate.errors);quit(1);return
 view.install_scenario(candidate);view.set_weather_enabled(false);view.set_visual_effects_enabled(false)
 print("Map prepare/install ms: ",Time.get_ticks_msec()-begin,"; edges ",view.border_layer.segment_count())
 if failures:quit(1);return
 for id:String in view.data.provinces:view.data.visibility[id]=2
 for id:String in Native.read_json("C:/Riski/.tools/v298_before/army_supplies.json" if before else "res://data/content/army_supplies.json").get("saltpeter_main",[]):
  if view.data.provinces.has(id):view.data.provinces[id].resource="saltpeter"
 view.overlay_layer.build_economic_markers()
 var suffix:="after" if "--after" in OS.get_cmdline_user_args() else "before"
 view.set_map_mode("Political");view.focus_position(Vector2(-4497.262,3659.224),6.0);await settle()
 await RenderingServer.frame_post_draw;root.get_texture().get_image().save_png("res://reports/v298_borders_"+suffix+".png")
 view.set_map_mode("Areas");view.focus_province("JPN-001000",2.0);await settle()
 await RenderingServer.frame_post_draw;root.get_texture().get_image().save_png("res://reports/v298_areas_"+suffix+".png")
 view.set_map_mode("Trade goods");view.focus_province("JPN-000266",8.0);await settle()
 await RenderingServer.frame_post_draw;root.get_texture().get_image().save_png("res://reports/v298_goods_"+suffix+".png")
 print("Map evidence ",suffix," completed");quit(0)
