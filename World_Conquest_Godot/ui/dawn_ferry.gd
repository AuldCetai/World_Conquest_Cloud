extends Node2D
## The ferry and its passengers share the title's original brushwork. The
## polygons trace opaque wood and clothing, leaving the sky between posts open.
const CUTS := [
	# Gunwale, prow and hull.
	[1380,728,1385,727,1391,731,1404,728.5,1413,731,1432,730.5,1456,732,1478,734,1502,732,1510,736,1522,736,1535,735,1540,733,1542,732,1548,735,1555,731,1559,731,1558,735,1552,741,1548,748,1543,752,1523,754,1493,753,1461,751,1429,750,1408,748,1397,746,1391,742,1386,735,1380,731],
	# Thatched canopy.
	[1407,705,1427,690.5,1492,691.5,1497,693,1513,705,1512,707,1474,708.5,1410,706.5],
	[1419.5,705,1421.5,705,1421.5,733,1419.5,733],
	[1444,705,1446,705,1445.5,730.5,1444,730.5],
	[1470,706,1472,706,1472,736,1470,736],
	[1500.4,706,1502.6,706,1502.6,735,1500.4,735],
	# Passengers.
	[1426,731,1430,725,1432,719,1434,717,1433,715,1429,715,1435,710.5,1439,711.5,1443,714,1440,716,1439,719,1443,722,1445,730,1448,733,1427,733],
	[1450,733,1453,724,1456,721,1456,717,1452,716,1459,711,1465,714.5,1466,716,1461,718,1461,720,1465,724,1468,733],
	[1480,735,1481,725,1485,720,1485,718,1482,716,1489,711,1494,716,1491,718,1490,720,1495,723,1499,733,1499,736],
	# Poler's hat, jacket and legs. The long pole has its own moving pivot.
	[1516,680.5,1526,675,1536,682,1530,682,1530,686,1534,691,1537,697,1536,705,1534,710,1535,721,1519,720,1520,709,1517,705,1520,695,1521,690,1524,687,1522,682],
	[1519,719,1527,719,1524,735,1520,736],
	[1528,719,1534,719,1533,736,1530,737]
]
const ORIGIN := Vector2(1376,672)
const PART_SIZE := Vector2i(190,86)
const AA := 3
const BOUNDS := Rect2(-321,-110,441,202)
const PASS_SECONDS := 47.65
# Ease out of the bend as the channel straightens in the foreground.
const ENTRY_SLOPE := .063
const BEND := .000078
const STRAIGHTEN := -.000000034
var _paint := ShaderMaterial.new()

# Rasterize the small coverage mask only once. Supersampling preserves the
# thin roof posts when the boat is still far away under the bridge.
static func _coverage() -> ImageTexture:
	var mask := Image.create_empty(PART_SIZE.x*AA,PART_SIZE.y*AA,false,Image.FORMAT_L8)
	for outline: Array in CUTS:
		var points := PackedVector2Array()
		for j in range(0,outline.size(),2):
			points.append((Vector2(outline[j],outline[j+1])-ORIGIN)*AA)
		var bounds := Rect2(points[0],Vector2.ZERO)
		for p in points: bounds = bounds.expand(p)
		for row in range(floori(bounds.position.y),ceili(bounds.end.y)):
			var y := row+.5
			var hits := PackedFloat32Array()
			var last := points[-1]
			for point in points:
				if (last.y>y)!=(point.y>y):
					hits.append(lerpf(last.x,point.x,(y-last.y)/(point.y-last.y)))
				last=point
			hits.sort()
			for k in range(1,hits.size(),2):
				var lo := roundi(hits[k-1])
				mask.fill_rect(Rect2i(lo,row,roundi(hits[k])-lo,1),Color.WHITE)
	mask.generate_mipmaps()
	return ImageTexture.create_from_image(mask)

func setup(art: Texture2D) -> void:
	name = "RiverFerry"
	_paint.shader = preload("res://ui/dawn_ferry.gdshader")
	_paint.set_shader_parameter("painting",art)
	_paint.set_shader_parameter("cutout",_coverage())
	_paint.set_shader_parameter("bounds",Vector4(BOUNDS.position.x,BOUNDS.position.y,BOUNDS.size.x,BOUNDS.size.y))
	material = _paint

func _draw() -> void:
	draw_rect(BOUNDS,Color.WHITE)

func sample_at(phase: float, period: float) -> void:
	# Stay behind the near bank until the last ripple has cleared downstream.
	var elapsed := fposmod(phase*period+32.4,period)
	visible = elapsed < PASS_SECONDS
	if not visible: return
	var u := elapsed/PASS_SECONDS
	var x := 616.+1290.*u*(.49+.51*u)
	var d := x-640.
	var s := .235+.00068*d+.00000028*d*d
	var t := phase*TAU
	var y := 657.+d*(ENTRY_SLOPE+d*(BEND+STRAIGHTEN*d))
	# The river tangent determines the projected waterline. The scale gradient
	# makes the approaching bow a little larger than the receding stern.
	var slope := ENTRY_SLOPE+d*(2.*BEND+3.*STRAIGHTEN*d)
	var growth := .00068+.00000056*d
	# Keep the wake on the river. Only the loaded hull responds to the
	# swell, with a much smaller, delayed motion from each pole stroke.
	position = Vector2(x,y)
	scale = Vector2.ONE*s
	var draft := 2.65+.46*sin(6.*t-.5)+.12*sin(10.*t-1.6)
	var pitch := .0029*sin(6.*t-1.45)+.001*sin(10.*t-.68)
	_paint.set_shader_parameter("trim",Vector2(draft,pitch))
	_paint.set_shader_parameter("boat",Vector4(position.x,position.y,s,t))
	# Taylor coefficients of the same curve in boat coordinates for the wake.
	_paint.set_shader_parameter("course",Vector4(slope,growth,(BEND+3.*STRAIGHTEN*d)*s,STRAIGHTEN*s*s))
