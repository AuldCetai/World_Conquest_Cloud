extends "res://tools/regression_frontier.gd"
var app: Control
func screenshot(file: String) -> void:
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/"+file+".png")==OK,"Screenshot "+file)
func close_dialogs() -> void:
 for child: Node in app.get_children():
  if child is AcceptDialog and child!=app.setup_window:child.hide();child.queue_free()
 await settle()
func run() -> void:
 root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
 var dates=preload("res://ui/campaign_date.gd")
 var calendar:Dictionary={"day":5,"date":{"year":1500,"month":2,"day":28}}
 check(dates.expires(6,calendar)=="1 Mar 1500 (1 days)","1500 is not a leap year; deadline offset")
 calendar.date.year=1600
 check(dates.expires(6,calendar)=="29 Feb 1600 (1 days)","1600 is a Gregorian leap year")
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup(app.scenarios[0].map);await settle()
 app.recommended_continents.current_tab=4;app._filter_recommended_continent(4);await settle()
 var oceania:=0
 for flag:Node in app.recommended_flags.get_children():
  if str(flag.get_meta("continent",""))=="Oceania":oceania+=1
 check(oceania==8,"Eight Oceania recommendations")
 check(app.country_menu.get_popup().get_item_tooltip(0).contains("Ruler:"),"Nation selector has hover details")
 await screenshot("v298_setup")
 app._choose_setup_tag("JASH");app.setup_window.hide()
 check(app.start_campaign(app.scenarios[0],"JASH"),"Updated campaign starts")
 app._pause_clock();app._resume_after_event=false;await settle()
 check(app.world_map.border_layer.segment_count()==490106,"Targeted shared-border cache installed")
 var width:=minf(426.,app.map_stage.size.x*.45)
 var base:=minf(width,ceilf((app.minimap.size.y-12)*app.world_map.data.world_rect.size.aspect())+12)
 check(absf(app.minimap.size.x-minf(app.map_stage.size.x-64,base*1.5))<2,"Minimap width increased by 50 percent")
 var capital:=str(app.state.countries.JASH.capital)
 app._select_province(capital);await settle()
 var inspector=app._province_inspector
 inspector._tabs.current_tab=3;app._render_inspection(capital);await settle()
 check(inspector._local_goods.columns==2 and inspector._local_goods.get_child_count()>0,"Local production displayed in two columns")
 check(inspector.get_global_rect().end.x<=root.size.x+1,"Goods sidebar stays within viewport")
 await screenshot("v298_local_goods")
 var inspected:=Native.invoke("inspect",{"province":capital,"building_previews":true})
 check(inspected.get("local_production",[]).size()>0,"Native production ledger has amounts and units")
 inspector._tabs.current_tab=1;app._render_inspection(capital);app._filter_buildings("admin");await settle()
 var state_offices:=true
 for office:String in ["Agricultural Office","Commercial Office","Public Works Office"]:
  var tile=app._building_grid.get_node("Build_"+office.replace(" ","_"));state_offices=state_offices and tile.visible and tile.icon!=null
 check(state_offices,"All three State offices appear with raster icons under State")
 await screenshot("v298_state_buildings")
 app._open_nation_management("Country");await settle()
 var board=app._nation_panel.find_child("ValuesBoard",true,false)
 check(board!=null,"Values board exists")
 if board!=null:
  var page:Node=board
  while page.get_parent()!=null and not page.get_parent() is TabContainer:page=page.get_parent()
  if page.get_parent() is TabContainer:page.get_parent().current_tab=page.get_index()
  check(board.ornaments.size()==8,"All eight Values labels decorated")
  var loaded:=true
  for icon:TextureRect in board.ornaments:loaded=loaded and icon.texture!=null
  check(loaded,"Values ornaments load existing menu assets")
  await settle();await screenshot("v298_values")
 await close_dialogs()
 app._open_nation_management("Estates");await settle()
 var stats=app._nation_panel.find_children("EstateStats","GridContainer",true,false)
 check(not stats.is_empty() and stats[0].columns==2,"Estate statistics compacted to 2 by 2")
 var plus=app._nation_panel.find_children("ChoosePrivilege","Button",true,false)
 check(not plus.is_empty() and plus[0].text=="+" and plus[0].get_parent() is HBoxContainer,"Horizontal privileges beside plus selector")
 await screenshot("v298_estates");await close_dialogs()
 var frontier:=""
 for id:String in app.map_catalog.provinces:
  var p:Dictionary=app.map_catalog.provinces[id]
  if p.get("owner","")=="Neutral" and not p.get("water",false) and not p.get("impassable",false):frontier=id;break
 check(Native.invoke("developer_option",{"option":"reveal_map","enabled":true}).get("ok",false),"Disposable non-Ironman fixture reveals map")
 app._render_state(Native.invoke("snapshot"));app._select_province(frontier);await settle()
 # A read-only native inspection fixture grants no exploration/ownership in the campaign.
 var unknown:Dictionary=Native.invoke("inspect",{"province":frontier})
 check(unknown.get("ok",false),"Real uncolonized inspection available after developer reveal")
 inspector.show_province(unknown);await settle()
 check(inspector._colonization_odds.visible and inspector._colonization_odds.text.contains("0.625%"),"Pre-colonization chances include precious metals")
 await screenshot("v298_unknown")
 var host:=VBoxContainer.new();root.add_child(host)
 var choice:Button=preload("res://ui/japan_event_panel.gd")._choice(app,host,{"label":"Provide relief","effects":[{"text_en":"Treasury: -25 gold","tone":"negative"}]},0)
 check(choice.tooltip_text.contains("-25 gold"),"Event effects are in the choice tooltip")
 var visible_effect:=false
 for node:Node in host.find_children("*","Label",true,false):visible_effect=visible_effect or node.text.contains("-25 gold")
 check(not visible_effect,"Mechanical effects omitted from event narrative")
 check(preload("res://ui/event_effects.gd").tooltip({"random_outcome":{"good_chance_percent":25,"good_outcome":"Relief arrives","good_effect":{"treasury":10},"other_effect":{"stability":-2}}}).contains("25%"),"Generic random-outcome probabilities remain in choice tooltips")
 host.queue_free()
 var dialog:=AcceptDialog.new();app.add_child(dialog)
 preload("res://ui/japan_event_panel.gd").populate(app,dialog,{"type":"jp_event","heading":"EVENT","title":"A Burden on the Granaries","description":"Winter stores dwindle as carts arrive from the countryside. Households look to their ruler for relief, while the treasury must carry the cost.","options":[{"label":"Provide relief","effects":[{"text_en":"Treasury: -25 gold","tone":"negative"}]}]})
 dialog.popup_centered();await settle();await screenshot("v298_event")
 dialog.hide();dialog.queue_free()
 print("v298 focused GUI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
