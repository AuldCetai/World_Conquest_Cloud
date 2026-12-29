extends CanvasLayer
## Resolution-independent gilt trim: no extra texture or map-layer uploads.
var surface:=Control.new()
var frame: Window
func configure(dialog: Window, world_event: bool = false) -> void:
 name="EventOrnament"
 layer=100
 frame=dialog
 surface.name="GiltEventBorder"
 surface.mouse_filter=Control.MOUSE_FILTER_IGNORE
 add_child(surface)
 if world_event:
  var painting:=NinePatchRect.new()
  painting.name="WorldEventPainting"
  painting.texture=load("res://Assets/backgrounds/world_event_frame_v292.png")
  painting.draw_center=false
  painting.patch_margin_left=180;painting.patch_margin_right=180
  painting.patch_margin_top=130;painting.patch_margin_bottom=130
  painting.scale=Vector2.ONE*.2
  painting.mouse_filter=Control.MOUSE_FILTER_IGNORE
  surface.add_child(painting)
 else:surface.draw.connect(_paint)
 frame.size_changed.connect(_fit)
 _fit()
func _fit() -> void:
 surface.size=Vector2(frame.size)
 var painting:=surface.get_node_or_null("WorldEventPainting") as NinePatchRect
 if painting!=null:painting.size=surface.size/.2
 surface.queue_redraw()
func _paint() -> void:
 var size:=surface.size
 var gold:=Color("#e9c278")
 var shade:=Color("#795b32")
 for inset: float in [4.,9.]:
  surface.draw_style_box(_trim(gold if inset==4. else shade),Rect2(Vector2.ONE*inset,size-Vector2.ONE*inset*2.))
 for corner: Vector2 in [Vector2(15,15),Vector2(size.x-15,15),Vector2(15,size.y-15),size-Vector2(15,15)]:
  var points:=PackedVector2Array([corner+Vector2(-7,0),corner+Vector2(0,-7),corner+Vector2(7,0),corner+Vector2(0,7),corner+Vector2(-7,0)])
  surface.draw_colored_polygon(points,Color("#52371e"))
  surface.draw_polyline(points,gold,1.4,true)
  surface.draw_circle(corner,2.,gold)
 for x: float in [size.x*.5]:
  for y: float in [7.,size.y-7.]:
   var center:=Vector2(x,y)
   surface.draw_line(center-Vector2(25,0),center-Vector2(9,0),gold,1.4,true)
   surface.draw_line(center+Vector2(9,0),center+Vector2(25,0),gold,1.4,true)
   surface.draw_arc(center,4.,0,TAU,20,gold,1.2,true)
static func _trim(colour: Color) -> StyleBoxFlat:
 var trim:=StyleBoxFlat.new()
 trim.bg_color=Color.TRANSPARENT
 trim.border_color=colour
 trim.set_border_width_all(1)
 trim.set_corner_radius_all(7)
 return trim
