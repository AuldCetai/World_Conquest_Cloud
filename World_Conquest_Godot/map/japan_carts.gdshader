shader_type canvas_item;
render_mode unshaded;
uniform sampler2D waypoints : filter_nearest, repeat_disable;
uniform sampler2D caravan : source_color, filter_linear_mipmap, repeat_disable;
uniform float clock_override = -1.;
varying vec4 tint;
varying float regional;

vec2 point(int row, int i) {
	return texelFetch(waypoints, ivec2(clamp(i,0,95),row), 0).rg;
}

void vertex() {
	float clock = clock_override >= 0. ? clock_override : TIME;
	bool korean = INSTANCE_CUSTOM.r > .5;
	regional = korean ? 1. : 0.;
	int row = korean ? int(INSTANCE_CUSTOM.r + .5) : INSTANCE_ID;
	float id = float(row);
	float seed = fract((id+1.0)*.618034);
	// Integer periods avoid a jump when the Godot clock wraps each hour.
	float laps = 30.0 + floor(22.0*fract(id*.4567));
	float progress = fract(seed + clock/3600.0*laps);
	// Reserve the last tenth of a route for the tail to arrive before the
	// whole group starts again. No follower can wrap to the opposite end.
	if (korean) progress = clamp(progress*1.1 - INSTANCE_CUSTOM.b,0.,1.);
	if (fract(id*.3127) < .5) progress = 1.0-progress;
	float t = progress*95.0;
	int i = int(floor(t));
	vec2 a = point(row,i);
	vec2 b = point(row,i+1);
	vec2 before = point(row,i-1);
	vec2 after = point(row,i+2);
	vec2 direction = mix(b-before,after-a,fract(t));
	vec2 axis = direction / max(length(direction),.00001);
	if (fract(id*.3127) < .5) axis *= -1.;
	vec2 direct = mix(a,b,fract(t));
	mat2 bearing = mat2(axis, vec2(-axis.y,axis.x));
	vec2 size = vec2(1.34,.67);
	float offset = .027;
	if (korean) {
		float tile = INSTANCE_CUSTOM.g;
		size = tile < 4. ? vec2(1.86,1.04) : (tile < 8. ? vec2(1.34,.83) : vec2(.91,.70));
		// Different cadence for people and beasts. The two poses alternate feet,
		// shoulder and head positions while leaving the cart bed steady.
		float phase = fract(seed + INSTANCE_CUSTOM.b*9. + clock/3600.*(tile < 8. ? 3100. : 3850.));
		float gait = step(.5,phase);
		offset += .014*sin(phase*6.283185);
		UV = (vec2(mod(tile,4.),floor(tile*.25)+3.*gait) + UV) / vec2(4.,6.);
	}
	VERTEX = direct + bearing*(VERTEX*size + vec2(0.,offset));
	float fade = smoothstep(.015,.09,min(progress,1.-progress));
	tint = vec4(mix(vec3(.94,.84,.68),vec3(1.,1.,.98),seed),fade*COLOR.a*INSTANCE_CUSTOM.a);
}

void fragment() {
	COLOR = (regional > .5 ? texture(caravan,UV) : texture(TEXTURE,UV))*tint;
}
