extends Node2D
## All layers use the painting's native coordinates. The parent TextureRect
## owns cover/cropping, so the sky and foreground keep their registration.
const PERIOD := 48.0
const AIR_PERIOD := 24.0
const CANVAS := Vector2(1672, 941)
const PETALS := 66
var _river := ShaderMaterial.new()
var _blossom := ShaderMaterial.new()
var _birds := preload("res://ui/dawn_cranes.gd").new()
var _ferry := preload("res://ui/dawn_ferry.gd").new()
var _clock := 0.0

func setup(art: TextureRect) -> void:
	name = "DawnScene"
	var grain := FastNoiseLite.new()
	grain.seed = 1489
	grain.noise_type = FastNoiseLite.TYPE_SIMPLEX_SMOOTH
	grain.frequency = .028
	grain.fractal_octaves = 4
	var texture := ImageTexture.create_from_image(grain.get_seamless_image(192, 192, false, false, .2))
	_river.shader = preload("res://ui/dawn_landscape.gdshader")
	_river.set_shader_parameter("breeze", texture)
	art.material = _river
	art.resized.connect(func(): scale = art.size / CANVAS)
	scale = art.size / CANVAS
	add_child(_birds)
	_ferry.setup(art.texture)
	add_child(_ferry)
	_make_petals()
	visibility_changed.connect(_sync_visibility)
	_sync_visibility()
	sample_at(0.)

func _sync_visibility() -> void:
	set_process(is_visible_in_tree())

func _make_petals() -> void:
	# Spread launch times within each depth band. A single batch is retained
	# while the menu is hidden. No particle nodes or per-frame CPU spawning.
	var petals := MultiMesh.new()
	petals.transform_format = MultiMesh.TRANSFORM_2D
	petals.use_custom_data = true
	petals.mesh = QuadMesh.new()
	petals.instance_count = PETALS
	petals.custom_aabb = AABB(Vector3(-80,-80,-1),Vector3(CANVAS.x+160,CANVAS.y+160,2))
	var rng := RandomNumberGenerator.new()
	rng.seed = 1400412
	for i in PETALS:
		var depth := (i + rng.randf()) / PETALS
		petals.set_instance_transform_2d(i,Transform2D.IDENTITY)
		petals.set_instance_custom_data(i,Color(fposmod(i*.618034 + rng.randf()*.18,1.),rng.randf(),rng.randf(),depth))
	_blossom.shader = preload("res://ui/dawn_petals.gdshader")
	var batch := MultiMeshInstance2D.new()
	batch.name = "CherryBlossom"
	batch.material = _blossom
	batch.multimesh = petals
	add_child(batch)

func _process(delta: float) -> void:
	sample_at(_clock + minf(delta, .1))

func sample_at(seconds: float) -> void:
	_clock = fposmod(seconds, PERIOD)
	var phase := _clock / PERIOD
	var air_phase := fposmod(_clock,AIR_PERIOD)/AIR_PERIOD
	_river.set_shader_parameter("phase",air_phase)
	_river.set_shader_parameter("current_phase",phase)
	_blossom.set_shader_parameter("phase",air_phase)
	_birds.sample_at(air_phase)
	_ferry.sample_at(phase,PERIOD)
