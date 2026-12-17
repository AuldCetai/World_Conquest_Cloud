extends SceneTree
## Geometry checks only. Run headless from the game directory.
const Quays = preload("res://map/japan_harbor_layer.gd")
const REGION := "res://data/regions/ryukyu/geometry.json"
const YARD := Rect2(-2.30,-1.62,4.60,1.355)
var checks := 0
var failures := 0

func check(ok: bool, label: String) -> void:
	checks += 1
	if not ok:
		failures += 1
		printerr("FAIL ",label)

func point(pair: Array) -> Vector2:
	return Vector2(pair[0],pair[1])

func inside(box: Rect2, town: Vector2, radius: float) -> bool:
	var closest := town.clamp(box.position,box.end)
	return town.distance_to(closest) + .001 >= radius

func corners(box: Rect2, frame: Transform2D) -> PackedVector2Array:
	return frame * PackedVector2Array([box.position,Vector2(box.end.x,box.position.y),
		box.end,Vector2(box.position.x,box.end.y)])

func _initialize() -> void:
	var module: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(REGION))
	var layer := Quays.new()
	var broad := 0
	var three := 0
	for row: Dictionary in module.harbors:
		var id: String = row.province
		var frame := Transform2D(float(row.angle),Vector2.ONE*float(row.scale),0.,point(row.point))
		var inverse := frame.affine_inverse()
		var drive: Array = module.road_paths[id][0]
		check(row.get("public_road",false) and drive.size() == row.connector.size(),id+" public driveway")
		check(point(drive[-1]).distance_to(frame*Vector2(0,-.6)) < .001,id+" dry pier join")
		var town := inverse * point(drive[0])
		# Use the actual baked miter and the outer edge of the road shoulders.
		var edges: Array[PackedVector2Array] = []
		for strip: Array in module.road_paths[id]:
			var ribbon := PackedVector2Array()
			for v: Array in strip:
				ribbon.append(point(v)+Vector2(v[2],v[3])*.2075)
			for i in range(strip.size()-1,-1,-1):
				var v: Array = strip[i]
				ribbon.append(point(v)-Vector2(v[2],v[3])*.2075)
			edges.append(ribbon)
		if row.narrow:
			check(layer._quay_stores(row,10,false).is_empty(),id+" keeps offshore storage")
			continue
		broad += 1
		for island: bool in [false,true]:
			for level in range(1,11):
				var stores := layer._quay_stores(row,level,island)
				var minimum := 0 if level == 1 else (1 if level < 4 else 2)
				check(stores.size() >= minimum and stores.size() <= 3,id+" warehouse count")
				if not island and level==10 and stores.size()==3: three += 1
				var occupied: Array[Rect2] = []
				for store: Rect2 in stores:
					# Measure the real shadow, tile trim and shader padding.
					layer._vertices.clear()
					layer._indices.clear()
					layer._uv.clear()
					layer._colors.clear()
					layer._frame = frame
					var c := store.get_center()
					layer._warehouse(c.x,c.y,store.size.x,store.size.y,true)
					var bounds := Rect2(c,Vector2.ZERO)
					for vertex: Vector2 in layer._vertices:
						bounds = bounds.expand(inverse*vertex)
					check(YARD.encloses(bounds),id+" inside surveyed dry yard")
					check(inside(bounds,town,minf(2.5/float(row.scale),town.length()*.6)),id+" clear of town")
					for prior: Rect2 in occupied:
						check(not prior.intersects(bounds),id+" separate roofs")
					occupied.append(bounds)
					var roof := corners(bounds,frame)
					for edge: PackedVector2Array in edges:
						check(Geometry2D.intersect_polygons(roof,edge).is_empty(),id+" clear of road shoulders")
	layer.free()
	check(broad==21 and three>=15,"Ryukyu dry stores retained at maximum tier")
	print("Ryukyu quays ",checks," checks, ",failures," failures. ",three," of ",broad," full yards fit three stores.")
	quit(1 if failures else 0)
