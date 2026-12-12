extends SceneTree
## Build a 4x4 atlas of original overhead crown relief maps. The shader
## lights the relief from map north-west regardless of instance rotation.
## Run with Godot --headless --script res://tools/bake_japan_canopy.gd
const N := 128
const MID := Vector2(63.5,63.5)
const OUT := "res://assets/terrain/japan_canopy_profile.png"
var rng := RandomNumberGenerator.new()
var height := PackedFloat32Array()

func u(lo: float, hi: float) -> float:
	return rng.randf_range(lo,hi)

func pad(center: Vector2, axis: Vector2, major: float, minor: float, base: float, peak: float) -> void:
	var a := axis/major
	var b := axis.orthogonal()/minor
	var extent := maxf(major,minor)+1.
	for y in range(maxi(3,int(center.y-extent)),mini(N-3,ceili(center.y+extent))):
		for x in range(maxi(3,int(center.x-extent)),mini(N-3,ceili(center.x+extent))):
			var p := Vector2(x,y)-center
			var h := 1.0-Vector2(p.dot(a),p.dot(b)).length_squared()
			if h<=0.: continue
			var i := y*N+x
			height[i] = maxf(height[i],base+peak*sqrt(h))

func branch(p: Vector2, bearing: float, reach: float, width: float, base: float, crown: float, conifer: bool) -> void:
	var axis := Vector2.from_angle(bearing)
	pad(p,axis,reach,width,base,crown*.7)
	for i in (12 if conifer else 19):
		var theta := u(0.,TAU)
		var rad := sqrt(rng.randf())*.95
		var place := p+axis*reach*rad*cos(theta)+axis.orthogonal()*width*rad*sin(theta)
		var tip := axis.rotated(u(-.67,.67)) if conifer else Vector2.from_angle(theta)
		var r := width*u(.24,.49)
		pad(place,tip,r*(1.9 if conifer else 1.12),r*.81,base+crown*(.63-.48*rad*rad),crown*u(.25,.55))

func canopy(tile: int) -> void:
	height.fill(0.)
	rng.seed = 148200+tile*1387
	var species := tile >> 2
	var pine := species==3
	var cedar := species==1
	var conifer := pine or cedar
	var lobes := rng.randi_range(9,12) if cedar else rng.randi_range(6,9)
	var phase := u(0.,TAU)
	var lean := Vector2.from_angle(phase)*u(1.5,5.)
	var radius := 34. if conifer else 38.
	pad(MID,Vector2.RIGHT,radius,radius*.98,1.,19.)
	for tier in 3:
		var count := maxi(3,lobes-tier*2)
		for i in count:
			var theta := phase+TAU*(i+u(-.16,.16))/count+tier*2.15
			var axis := Vector2.from_angle(theta)
			var spread := u(.83,1.08)
			var p := MID+lean*.4*tier + axis*(32.5-tier*10.5)*spread
			var width := u(5.5,9.) if cedar else u(10.,14.) if pine else u(13.,18.)
			var length := u(17.,21.) if cedar else u(14.,18.5)
			var twist := u(-.22,.22) if cedar else u(-1.4,1.4)
			var z := 2.8+tier*6.+u(0.,3.7)
			branch(p,theta+twist,length*(1.-tier*.122),width*(1.-tier*.10),z,u(10.,17.),conifer)
	branch(MID+lean,phase,11.,8.5,21.,12.,conifer)
	# Small groups of leaves give the filtered silhouette a ragged edge.
	for i in 740:
		var p := MID+Vector2.from_angle(u(0.,TAU))*sqrt(rng.randf())*55.
		var z := height[int(p.y)*N+int(p.x)]
		if z<=0: continue
		var dir := (p-MID).normalized().rotated(u(-.9,.9))
		pad(p,dir,u(1.2,3.8),u(.7,1.8),z-.65,u(.65,2.1))

func sample_at(x: int,y: int) -> float:
	return height[clampi(y,0,N-1)*N+clampi(x,0,N-1)]

func gradient(x: int,y: int,d: int) -> Vector2:
	return Vector2(sample_at(x-d,y)-sample_at(x+d,y),sample_at(x,y-d)-sample_at(x,y+d))/(2.*d)

func _initialize() -> void:
	height.resize(N*N)
	var atlas := Image.create(N*4,N*4,false,Image.FORMAT_RGBA8)
	for tile in 16:
		canopy(tile)
		for y in N:
			for x in N:
				var z := height[y*N+x]
				if z<=0.: continue
				var g := gradient(x,y,1)*.23 + gradient(x,y,4)*.36 + gradient(x,y,9)*.54
				var normal := g/sqrt(.47+g.length_squared())
				var fine := z-(sample_at(x-4,y)+sample_at(x+4,y)+sample_at(x,y-4)+sample_at(x,y+4))*.25
				var light := clampf(.12+z*.022+fine*.034+u(-.052,.052),.1,1.)
				var opacity := smoothstep(0.,2.,z)*smoothstep(0.,4.,mini(mini(x,N-1-x),mini(y,N-1-y)))
				atlas.set_pixel(tile%4*N+x,(tile>>2)*N+y,Color(normal.x*.5+.5,normal.y*.5+.5,light,opacity))
	atlas.fix_alpha_edges()
	var error := atlas.save_png(OUT)
	print("Japan canopy generated ",error)
	quit(error)
