extends "res://tools/regression_frontier.gd"
var app:Control
func screenshot(file:String) -> void:
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func run() -> void:
 root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup(app.scenarios[0].map);await settle();app._choose_setup_tag("JMNG");app.setup_window.hide()
 check(app.start_campaign(app.scenarios[0],"JMNG"),"Non-Japanese country starts under current shared research rules")
 app._pause_clock();app._resume_after_event=false;await settle()
 var cap:=str(app.state.countries.JMNG.capital);app._select_province(cap);await settle()
 var inspector=app._province_inspector
 inspector._tabs.current_tab=1;app._render_inspection(cap);await settle()
 var data:=Native.invoke("inspect",{"province":cap,"building_previews":true})
 var gates:=true
 for building:String in data.building_previews:
  if not bool(data.building_previews[building].get("visible",true)):
   var tile=app._building_grid.get_node("Build_"+building.replace(" ","_"));gates=gates and not tile.visible
 check(gates,"Sidebar hides locked and unsuitable buildings even when built levels exist")
 check(not data.building_previews.Nitrary.visible,"Nitrary hidden before required industrial research")
 check(data.building_previews["Agricultural Office"].eligible and data.building_previews["Agricultural Office"].reason.contains("treasury"),"Live packed Elite census passes office gates; insufficient treasury disables purchase")
 check(data.building_previews["Agricultural Office"].development_type=="Agriculture","Office tooltip reports actual development track")
 check(preload("res://ui/japan_building_icons.gd").texture("Nitrary")!=null and preload("res://ui/japan_building_icons.gd").texture("Pasture")!=null,"New building raster icons load")
 for key:String in ["coal","horses"]:check(ResourceLoader.exists("res://Assets/ui/goods/"+key+".png"),"Good icon imported: "+key)
 app._filter_buildings("admin");await settle();await screenshot("v299_state_offices")
 inspector._tabs.current_tab=3;app._render_inspection(cap);await settle()
 var marker:=false
 for label:Node in inspector._pages.Goods.find_children("*","Label",true,false):
  if label.is_visible_in_tree() and label.text.contains("gold/month"):marker=true
 check(not marker,"No visible gold/month markers in Goods")
 check(inspector.get_global_rect().end.x<=root.size.x+1,"Goods sidebar stays within viewport")
 await screenshot("v299_goods")
 var locked=preload("res://ui/building_button.gd").new();root.add_child(locked)
 locked.update_availability({"visible":false,"eligible":false,"level":3},true)
 check(not locked.visible,"Built levels cannot bypass technology/location visibility")
 locked.update_availability({"visible":true,"eligible":true,"can_build":false,"availability":"resources","level":1},true)
 check(locked.visible and locked.disabled,"Resource shortages remain visible but disabled")
 locked.queue_free()
 app._open_nation_management("Military");await settle()
 var supplies=app._nation_panel.find_child("Army Supplies",true,false)
 check(supplies!=null,"Army Supplies page exists")
 if supplies!=null:
  supplies.get_parent().current_tab=supplies.get_index();await settle()
  var found:=false
  for label:Node in supplies.find_children("*","Label",true,false):found=found or label.text.begins_with("Horses:")
  check(found,"Military panel displays horse reserves and projected supply")
  await screenshot("v299_supplies")
 var quotes:=Native.invoke("army_supplies");var before:float=float(quotes.country.weapon_horses)
 Native.invoke("army_supplies");check(float(Native.invoke("army_supplies").country.weapon_horses)==before,"Reading current supply projection never credits stock")
 print("v299 focused GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
