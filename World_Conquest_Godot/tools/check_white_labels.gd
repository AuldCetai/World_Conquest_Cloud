extends SceneTree
class Camera extends Control:
 var zoom:=1.0
 func world_to_screen(point: Vector2) -> Vector2:return point
 func screen_to_world(point: Vector2) -> Vector2:return point
class Sample extends Control:
 var map_view=Camera.new()
 var data={"visibility":{"sample":2}}
 var label_mode:="Provinces"
 var labels=preload("res://map/static_location_labels.gd").new()
 var records: Array=[]
 func _on_screen(_point: Vector2, _margin: float) -> bool:return true
 func _ready() -> void:
  labels.font=load("res://assets/fonts/Sekuya-Regular.ttf")
  var text:="Kyoto"
  var height: float=labels.font.get_height(16)
  records=[{"point":Vector2(120,70),"min_zoom":0,"scale":1.0,"size":Vector2(100,height),"height":height,"ascent":labels.font.get_ascent(16),"text":text,"ids":["sample"],"glyphs":labels.curved_glyphs(text,height,labels.font.get_ascent(16))}]
  labels._province_cells=labels._index(records)
 func _draw() -> void:
  draw_rect(Rect2(0,0,240,140),Color("#6c8861"))
  labels.draw(self,records)
func _initialize() -> void:run.call_deferred()
func run() -> void:
 root.size=Vector2i(240,140)
 root.content_scale_size=Vector2i(240,140)
 var sample=Sample.new();root.add_child(sample)
 for i in 8:await process_frame
 await RenderingServer.frame_post_draw
 var image:=root.get_texture().get_image()
 image.save_png("res://reports/ui_v254/white_labels_after.png")
 var whites:=0
 var darks:=0
 for y in range(50,90):
  for x in range(65,175):
   var color:=image.get_pixel(x,y)
   if minf(color.r,minf(color.g,color.b))>.96:whites+=1
   if maxf(color.r,maxf(color.g,color.b))<.50:darks+=1
 var ok: bool=whites>20 and darks>10 and sample.labels.drawn_records.size()==1
 print("White label rendering: ",ok," white pixels=",whites," dark outline pixels=",darks)
 sample.map_view.free()
 sample.queue_free()
 await process_frame
 quit(0 if ok else 1)
