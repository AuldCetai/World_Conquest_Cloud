extends SceneTree
const Finance=preload("res://ui/finance_menu.gd")
var checks:=0
var failures:=0
func check(ok: bool, label: String) -> void:
	checks+=1
	print("PASS " if ok else "FAIL ",label)
	if not ok:failures+=1
func _initialize() -> void:run.call_deferred()
func run() -> void:
	root.size=Vector2i(1280,900)
	var frame:=MarginContainer.new();root.add_child(frame);frame.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)
	for edge: String in ["left","top","right","bottom"]:frame.add_theme_constant_override("margin_"+edge,24)
	var panel:=Finance.new();frame.add_child(panel);panel.japanese_combat=true
	panel.setup({"income":100,"upkeep":30,"net":70},{},[],[])
	for i in 12:await process_frame
	check(panel._sliders.size()==5,"All five Finance sliders rendered")
	check(panel.theme.get_color("font_color","TooltipLabel")==Color.WHITE,"Finance tooltip text is white")
	for kind: String in panel._sliders:
		var slider: HSlider=panel._sliders[kind]
		check(slider.tooltip_text.length()>160 and not slider.tooltip_text.contains("use the slider"),"Cost explanation: "+kind)
		var before: String=slider.tooltip_text
		slider.value=60
		check(slider.tooltip_text!=before and slider.tooltip_text.contains("60%"),"Tooltip follows slider: "+kind)
	check(panel._sliders.development.tooltip_text.contains("No direct monthly gold charge"),"Development does not claim a nonexistent charge")
	check(panel._sliders.army_maintenance.tooltip_text.contains("0.85x") and panel._sliders.army_maintenance.tooltip_text.contains("94.0%"),"Army funding and morale formulas retained")
	check(panel._sliders.taxation.tooltip_text.contains("1.15x"),"Taxation multiplier matches native formula")
	root.warp_mouse(panel._sliders.army_maintenance.global_position+Vector2(70,12))
	for i in 60:await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png("res://reports/v274_finance_gui.png")
	print("v274 actual Finance GUI: ",checks," checks, ",failures," failures")
	quit(0 if failures==0 else 1)
