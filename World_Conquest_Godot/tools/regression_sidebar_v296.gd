extends "res://tools/regression_frontier.gd"
const Content = preload("res://ui/nation_content.gd")
func run() -> void:
 root.set_disable_input(true);root.gui_embed_subwindows=true;root.size=Vector2i(1420,900);root.content_scale_size=root.size
 var app=load("res://ui/Main.tscn").instantiate();root.add_child(app);await settle()
 app._show_setup(app.scenarios[0].map);await settle();app._choose_setup_tag("JASH");await settle()
 check(app._setup_identity.text.contains("Content:"),"Main menu selected nation has content marker")
 check(app._setup_identity.tooltip_text.contains("Japanese clans") and app._setup_identity.tooltip_text.contains("World Events"),"Content tooltip lists actual regional events and special reform")
 var covered := Content.features(app._setup_catalog,app._setup_catalog.countries.JASH)
 check(covered.size()>=3,"Japan content detected from installed catalog")
 var blank:Dictionary={"tag":"test","capital":"x","primary_culture":"Unknown"}
 check(Content.features({"provinces":{"x":{"region":"Uncovered"}}},blank).is_empty(),"No false unique content for uncovered nation")
 check(Content.marker({"provinces":{"x":{"region":"Uncovered"}}},blank).contains("Random"),"Uncovered nation explains Random fallback")
 app.setup_window.hide()
 check(app.start_campaign(app.scenarios[0],"JASH"),"Merged campaign starts")
 app._pause_clock();app._resume_after_event=false;app._pending_button.hide()
 var own:Dictionary={}
 for a:Dictionary in app.state.armies:
  if a.owner==app.state.player_tag:own=a;break
 app._select_province(str(own.province));await settle()
 var inspector=app._province_inspector
 var height:float=inspector._image.size.y
 check(is_equal_approx(height,float(inspector.PREVIEW_HEIGHT)),"Portrait uses fixed expected height")
 for tab in inspector._tabs.get_tab_count():
  inspector._tabs.current_tab=tab;await settle()
  check(is_equal_approx(inspector._image.size.y,height),"Identical portrait height in tab "+str(tab))
 app._select_army(str(own.id),false);await settle()
 var panel=app._army_inspector
 var army_height:float=panel.image.size.y
 panel._recruit_button.button_pressed=true;await settle()
 check(is_equal_approx(panel.image.size.y,army_height),"Recruitment leaves army portrait height unchanged")
 var unit_id:=""
 for u:Dictionary in app.state.military.unit_roster:
  if u.available and panel.JapanUnitRoster.local_reason(u,true).is_empty():unit_id=str(u.id);break
 check(not unit_id.is_empty(),"Available recruitable unit exists")
 panel._roster.rows[unit_id].plus.pressed.emit();await settle()
 check(not panel._recruit_commit.disabled,"Specific-army recruitment commit enabled")
 panel._recruit_commit.pressed.emit();await settle()
 var found:=false
 for order:Dictionary in app.state.military.recruitment_queue:
  if order.get("reinforce_army","")==str(own.id):found=true
 check(found,"Actual recruit controls enqueue for the selected army")
 check(panel._recruit_panel.visible and panel._recruit_button.button_pressed,"Recruitment view remains open after submission")
 app.state.military.recruitment_queue_slots=0
 panel._refresh_recruitment();await settle()
 check(panel._recruit_commit.disabled and panel._roster.rows[unit_id].plus.disabled,"Full queue greys out commit and plus buttons")
 check(panel._recruit_panel.visible and not panel._roster._block.visible,"Full army queue adds no status row or view change")
 check(is_equal_approx(panel.image.size.y,army_height),"Full queue does not resize portrait")
 app._select_province(str(own.province));inspector._tabs.current_tab=4;app._render_inspection(str(own.province));await settle()
 check(app._province_roster.rows[unit_id].plus.disabled,"Full province recruitment queue disables Recruit")
 check(not app._province_roster._block.visible,"Full province queue adds no status row")
 check(is_equal_approx(inspector._image.size.y,height),"Full province queue preserves image size")
 await RenderingServer.frame_post_draw
 check(root.get_texture().get_image().save_png("res://reports/v296_sidebar.png")==OK,"Sidebar screenshot")
 print("v296 GUI ",checks," checks; ",failures," failures")
 quit(1 if failures else 0)
