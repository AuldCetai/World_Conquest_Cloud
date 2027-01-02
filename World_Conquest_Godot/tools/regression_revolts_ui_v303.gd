extends "res://tools/regression_frontier.gd"
var app: Control
func run() -> void:
 root.gui_embed_subwindows=true;root.set_disable_input(true);root.size=Vector2i(1420,900);root.content_scale_size=root.size
 app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup(app.scenarios[0].map);await settle();app._open_nation_picker();await settle()
 var picker=app._nation_picker_dialog.find_child("NationSelectionMap",true,false).get_parent()
 check(not picker.preview.is_empty() and picker.picks!=null,"Atlas opens with baked images and pick raster")
 var entry: Dictionary=app.scenarios[0]
 check(picker._preview_matches(entry),"Current semantic atlas cache validates")
 var province: String=picker.catalog.countries.JASH.capital
 picker.catalog.provinces[province].temporary_test_bonus=99
 check(picker._preview_matches(entry),"Unrelated gameplay change preserves atlas")
 picker.catalog.provinces[province].erase("temporary_test_bonus")
 var owner: Variant=picker.catalog.provinces[province].owner
 picker.catalog.provinces[province].owner="JMNG"
 check(not picker._preview_matches(entry),"Changed depicted ownership rejects stale atlas")
 picker.catalog.provinces[province].owner=owner
 var bad_entry: Dictionary=entry.duplicate(true);bad_entry.polygons="res://project.godot"
 check(not picker._preview_matches(bad_entry),"Changed geometry rejects stale atlas")
 for mode: String in picker.MODES:
  picker._mode(mode);check(picker.texture!=null and picker.mode==mode,"Atlas mode "+mode)
 var picked:=0
 for tag: String in ["JASH","JMNG","JJOS","JNYU"]:
  var country: Dictionary=picker.catalog.countries.get(tag,{})
  if country.is_empty():continue
  var p: Dictionary=picker.catalog.provinces[country.capital];var uv: Vector2=picker._province_uv(p)
  if picker._province_at(uv*picker.map.size,Rect2(Vector2.ZERO,picker.map.size)).get("province","")==country.capital:picked+=1
 check(picked>=3,"Atlas raster resolves major capitals")
 app._close_nation_picker();app.setup_window.hide()
 if not check(app.start_campaign(entry,"JASH"),"Disposable campaign starts with revised native engine"):quit(1);return
 app._pause_clock();app._resume_after_event=false;await settle()
 check(app.state.has("rebellion_watch"),"Native snapshot publishes rebellion watch")
 var opener: Button=app._imperial_button
 check(opener.text.is_empty() and opener.icon_alignment==HORIZONTAL_ALIGNMENT_CENTER and opener.vertical_icon_alignment==VERTICAL_ALIGNMENT_CENTER,"Governing opener icon centered without offset text")
 check(preload("res://ui/governing_art.gd").icon("imperial")!=null and preload("res://ui/governing_art.gd").icon("mandate")!=null,"Both replacement governing emblems load")
 var watch=app._order_watch
 check(watch.filters.get_child_count()==5,"Orders includes Rebellions tab")
 watch.body.show();watch._filter(4);await settle()
 check(watch.empty.visible,"Empty rebellion tab renders safely")
 var rows: Array=[{"province":province,"name":"Kyoto","type":"estate","estate":"nobility","estate_kind":"nobility","unrest":78.5,"progress":100.0,"active":true,"enforce_days":120,"demand":"Grant a new privilege to the leading estate."}]
 app.state.rebellion_watch=rows
 watch.refresh(app.state,app._campaign_generation);watch._filter(4);await settle()
 check(watch._orders.size()==1 and watch._rows[0].visible,"Orders displays live revolt row")
 check(is_equal_approx(float(watch._orders[0].progress),2.0/3.0) and watch._rows[0].get_node("Line/Time").text=="120d","Active revolt bar and countdown show occupation enforcement progress")
 check(watch._rows[0].tooltip_text.contains("privilege"),"Revolt row exposes demand tooltip")
 var body=app._dialog("Military");app._open_military(body);preload("res://ui/popup_layout.gd").show_body(body);await settle()
 var page=body.find_child("Revolts",true,false)
 check(page!=null,"Military has Revolts subtab")
 if page!=null:
  var tabs: TabContainer=page.get_parent();tabs.current_tab=page.get_index();await settle()
  var buttons: Array=[];collect_buttons(page,buttons)
  var grants:=0
  for b: Button in buttons:
   if b.text=="Grant demands":grants+=1
  check(grants==1,"Estate revolt offers shared native Grant demands action")
  var progress: ProgressBar=find_progress(page)
  check(progress!=null and progress.is_visible_in_tree() and progress.size.y>=16 and progress.get_global_rect().intersects(root.get_visible_rect()),"Revolt progress bar has visible layout space")
  await RenderingServer.frame_post_draw
  check(root.get_texture().get_image().save_png("res://reports/v303_revolts.png")==OK,"Capture revolt panel evidence")
  app.state.rebellion_watch=[{"province":province,"name":"Kyoto","type":"nationalist","beneficiary":"JUES","unrest":80.0,"progress":100.0,"active":true,"enforce_days":55,"demand":"Restore Uesugi"}]
  await settle();buttons=[];collect_buttons(page,buttons);grants=0
  for b: Button in buttons:
   if b.text=="Grant demands":grants+=1
  check(grants==0,"Nationalist revolt cannot be negotiated")
 print("V303 UI: ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
func collect_buttons(node: Node, out: Array) -> void:
 if node is Button:out.append(node)
 for child in node.get_children():collect_buttons(child,out)

func find_progress(node: Node) -> ProgressBar:
 if node is ProgressBar:return node
 for child in node.get_children():
  var found:=find_progress(child)
  if found!=null:return found
 return null
