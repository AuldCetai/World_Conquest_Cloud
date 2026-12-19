extends Node2D
## A small number of local stands, painted on actual canopy instances.
## Petals are generated from surveyed trees, independent of the camera.
const GROVES := [
	Vector3(1203,1598,16), Vector3(1221,1586,11), Vector3(1255,1739,16), Vector3(1973,804,18), Vector3(1689,1554,15), Vector3(1392,1399,12), Vector3(842,1809,13), Vector3(1615,1348,16), Vector3(389,1897,13),
]
# Chosen from trees.bin excluding all potential dam, paddy and mine clearings.
const SOURCES := [
	[Vector2(1200.026,1596.275),Vector2(1200.536,1602.92),Vector2(1202.1,1591.314),Vector2(1208.597,1600.113),Vector2(1197.367,1596.477),Vector2(1206.268,1589.504),Vector2(1208.139,1597.074),Vector2(1198.733,1604.244),Vector2(1199.815,1591.704)],
	[Vector2(1220.48,1582.214),Vector2(1214.547,1585.723),Vector2(1223.522,1588.325),Vector2(1227.057,1581.675),Vector2(1213.21,1589.2),Vector2(1222.901,1580.337),Vector2(1225.726,1588.074),Vector2(1217.25,1584.43),Vector2(1228.012,1581.595)],
	[Vector2(1255.178,1739.555),Vector2(1255.489,1746.302),Vector2(1260.805,1742.385),Vector2(1258.972,1733.865),Vector2(1250.133,1736.288),Vector2(1249.919,1742.429),Vector2(1254.381,1731.955),Vector2(1244.24,1742.389),Vector2(1262.327,1731.154)],
	[Vector2(1971.073,804.459),Vector2(1969.792,798.053),Vector2(1966.193,809.711),Vector2(1977.788,804.14),Vector2(1973.152,811.054),Vector2(1981.754,798.883),Vector2(1964.582,802.401),Vector2(1976.082,795.342),Vector2(1960.065,808.269)],
	[Vector2(1685.396,1554.475),Vector2(1690.09,1558.507),Vector2(1696.739,1549.831),Vector2(1689.05,1548.645),Vector2(1680.38,1556.9),Vector2(1683.089,1549.784),Vector2(1684.753,1560.381),Vector2(1694.538,1558.38),Vector2(1688.88,1553.06)],
	[Vector2(1389.718,1402.162),Vector2(1394.239,1396.616),Vector2(1395.406,1402.578),Vector2(1383.773,1401.947),Vector2(1397.657,1392.556),Vector2(1400.021,1398.226),Vector2(1389.102,1405.829),Vector2(1389.686,1398.66),Vector2(1394.139,1393.095)],
	[Vector2(842.811,1806.106),Vector2(844.744,1812.38),Vector2(835.487,1807.276),Vector2(849.243,1808.867),Vector2(845.96,1802.467),Vector2(839.138,1805.253),Vector2(833.963,1810.822),Vector2(842.318,1813.62),Vector2(847.875,1811.701)],
	[Vector2(1614.862,1348.604),Vector2(1621.892,1347.299),Vector2(1607.903,1349.045),Vector2(1615.844,1341.991),Vector2(1619.076,1353.774),Vector2(1611.258,1354.265),Vector2(1609.645,1343.999),Vector2(1621.96,1340.504),Vector2(1604.269,1352.752)],
	[Vector2(392.081,1898.941),Vector2(396.027,1893.538),Vector2(384.205,1896.462),Vector2(388.52,1901.276),Vector2(396.198,1898.534),Vector2(393.408,1889.765),Vector2(384.283,1893.522),Vector2(386.018,1903.281),Vector2(389.602,1897.507)],
]
var _paint: ShaderMaterial
var _camera_zoom := Vector2.ZERO
var _drift_bounds: Array[Rect2] = []

static func bind_groves(paint: ShaderMaterial) -> void:
	paint.set_shader_parameter("groves",PackedVector3Array(GROVES))

func setup(extent: Vector2) -> void:
	name = "Sakura"
	visible = false
	var mesh := MultiMesh.new()
	mesh.transform_format = MultiMesh.TRANSFORM_2D
	mesh.use_custom_data = true
	mesh.mesh = QuadMesh.new()
	mesh.instance_count = 3 * 9 * SOURCES.size()
	mesh.custom_aabb = AABB(Vector3(-20.,-20.,-1.),Vector3(extent.x+40.,extent.y+40.,2.))
	var rng := RandomNumberGenerator.new()
	rng.seed = 140003
	var n := 0
	for stand: Array in SOURCES:
		var bounds := Rect2(stand[0],Vector2.ZERO)
		for origin: Vector2 in stand:
			bounds = bounds.expand(origin)
			for i in 3:
				mesh.set_instance_transform_2d(n,Transform2D(0.,origin))
				mesh.set_instance_custom_data(n,Color(rng.randf(),rng.randf(),rng.randf(),rng.randf()))
				n += 1
		# Petals travel to the east. Cover the full gust and flutter envelope
		# without keeping an off-screen grove active in neighbouring bays.
		_drift_bounds.append(bounds.grow_individual(1.,4.8,14.6,3.))
	_paint = ShaderMaterial.new()
	_camera_zoom = Vector2.ZERO
	_paint.shader = preload("res://map/sakura.gdshader")
	var batch := MultiMeshInstance2D.new()
	batch.material = _paint
	batch.multimesh = mesh
	add_child(batch)

func set_camera(zoom: float,shift: Vector2, dimensions: Vector2) -> void:
	var detail_zoom := preload("res://map/japan_closeup.gd").visual_zoom(zoom)
	if detail_zoom <= 5.5:
		hide()
		return
	var view := Rect2(-shift / zoom, dimensions / zoom)
	for bounds: Rect2 in _drift_bounds:
		if view.intersects(bounds):
			visible = true
			var value := Vector2(zoom,detail_zoom)
			if value != _camera_zoom:
				_camera_zoom = value
				_paint.set_shader_parameter("camera_zoom",value)
			return
	hide()

func show_time(t: float) -> void:
	if visible: _paint.set_shader_parameter("seconds",t)
