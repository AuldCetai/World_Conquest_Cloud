shader_type canvas_item;
render_mode unshaded;
varying vec2 world_point;
varying float province_index;
varying float round_cap;
varying float layer_alpha;
uniform sampler2D province_state : filter_nearest, repeat_disable;
uniform float province_count = 1.0;
uniform vec4 base_color : source_color = vec4(.71,.65,.53,.80);
uniform bool shoulder = false;

float random_value(vec2 point) {
	return fract(sin(dot(point, vec2(127.1, 311.7))) * 43758.5453);
}

float soil_grain(vec2 point) {
	vec2 cell = floor(point);
	vec2 local = fract(point);
	local = local * local * (3.0 - 2.0 * local);
	return mix(mix(random_value(cell), random_value(cell + vec2(1.0, 0.0)), local.x),
		mix(random_value(cell + vec2(0.0, 1.0)), random_value(cell + vec2(1.0)), local.x), local.y);
}

void vertex() {
	world_point = VERTEX;
	province_index = round(COLOR.r*255.0)*256.0+round(COLOR.b*255.0);
	round_cap=COLOR.g;
	layer_alpha=COLOR.a;
}

void fragment() {
	int key = int(round(province_index));
	vec3 status = texelFetch(province_state, ivec2(key % int(province_count), key / int(province_count)), 0).rgb;
	float edge = mix(abs(UV.x), length(UV), round_cap);
	// Subpixel grit and mortar should converge on their average coverage
	// rather than alternate between a dark and a light sample as we pan.
	float grit_lod = 1.0 - smoothstep(.32,.82,3.1*fwidth(world_point.x));
	float grain = mix(.5,soil_grain(world_point * 3.1),grit_lod);
	float soil = soil_grain(world_point * .65);
	float pixel = max(.001, length(vec2(dFdx(UV.x), dFdy(UV.x))));
	float detail = 1.0 - smoothstep(.36, .86, pixel);
	// Rounded junctions use radial UVs. Their colour comes from the same soil
	// as both adjoining strips. Only the linear parts carry cartwheel tracks.
	float linear = detail * (1.0 - round_cap);
	float rut = abs(edge - .43 - .06 * (soil-.5));
	float worn = (1.0 - smoothstep(.025, .14 + .5 * pixel, rut)) * linear;
	float edge_tone = smoothstep(.5, .99, edge) * detail;
	vec3 earth = base_color.rgb * (.93 + .14 * soil + .13 * (grain - .5));
	earth *= 1.0 - .18 * worn - .10 * edge_tone;
	earth += vec3(.035, .028, .009) * (1.0 - edge) * linear;

	// Lay staggered blocks along the direction of travel. Derivatives are
	// measured before the stagger to avoid a blurred seam at every other row.
	vec2 blocks = vec2(UV.x + 1.0, UV.y * 3.85);
	vec2 footprint = max(fwidth(blocks), vec2(.001));
	blocks.y += floor(blocks.x) * .5;
	vec2 joint = abs(fract(blocks) - .5);
	vec2 mortar = clamp(min(.5+(joint-.46)/footprint,vec2(.08)/footprint),vec2(0.),vec2(1.));
	float paving_lod = (1.0 - smoothstep(.32, .78, max(footprint.x, footprint.y))) * linear;
	float tint = (random_value(floor(blocks)) - .5) * .13;
	vec3 stone = vec3(.655,.645,.59) * (.95 + .10 * grain);
	stone *= 1.0 + (tint - .23 * max(mortar.x, mortar.y)) * paving_lod;
	stone *= 1.0 - .13 * edge_tone;
	float paved = shoulder ? 0.0 : status.r;
	float start = mix(.58 + .14 * grain, .78, paved);
	float fringe = max(0.0,.62*pixel-.5*(1.0-start));
	float coverage = 1.0 - smoothstep(start-fringe, 1.0+fringe, edge);
	float opacity = mix(base_color.a * (.88 + .12 * soil), .98, paved);
	if (shoulder) {
		earth = vec3(.31,.245,.155) * (.95 + .10 * grain);
		opacity = .52;
	}
	COLOR = vec4(mix(earth, stone, paved), coverage * opacity * layer_alpha * status.g);

	// Manually improved roads use the full, already clipped verge width.
	// A light post road has dressed kerbs. Imperial paving uses bronze
	// edging with a dark slate inset and paired vermilion wayposts.
	if (status.b > .25) {
		float imperial = step(.75, status.b);
		vec3 kerb = mix(vec3(.32,.33,.31), vec3(.96,.715,.295), imperial);
		vec3 courses = mix(vec3(.86,.836,.745), vec3(.94,.893,.743), imperial);
		float cut = max(mortar.x, mortar.y);
		courses *= .98 + grain*.045 + (tint*.76 - cut*.38) * paving_lod;
		float aa = max(.01, pixel*.60);
		if (shoulder) {
			float phase = abs(fract(UV.y/3.6) - .5) * 3.6;
			float post_aa = max(.05,footprint.y * (.58/3.85));
			float post = (1.0 - smoothstep(.103-post_aa,.103+post_aa,phase)) * linear;
			vec3 post_cap = mix(vec3(.99,.88,.57),vec3(.69,.17,.08),imperial);
			kerb = mix(kerb,post_cap,post) * (.93 + grain*.12);
			coverage = 1.0 - smoothstep(.92 - aa, .99 + aa, edge);
			COLOR = vec4(kerb, coverage * min(1.0,layer_alpha*1.24) * status.g);
		} else {
			float rim = smoothstep(.69 - aa, .69 + aa, edge);
			vec3 border = mix(vec3(.53,.53,.47),vec3(.265,.257,.229),imperial);
			courses = mix(courses,border,rim*detail);
			coverage = 1.0 - smoothstep(.92 - aa, .99 + aa, edge);
			COLOR = vec4(courses, coverage * min(1.0,layer_alpha*1.24) * status.g);
		}
	}
}
