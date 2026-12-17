shader_type canvas_item;
render_mode unshaded;
uniform sampler2D waypoints : filter_nearest, repeat_disable;
varying vec4 tint;

vec2 point(int row, int i) {
	return texelFetch(waypoints, ivec2(clamp(i,0,95),row), 0).rg;
}

void vertex() {
	int row = INSTANCE_ID;
	float id = float(row);
	float seed = fract((id+1.0)*.618034);
	// Integer periods avoid a jump when the Godot clock wraps each hour.
	float laps = 30.0 + floor(22.0*fract(id*.4567));
	float progress = fract(seed + TIME/3600.0*laps);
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
	VERTEX = direct + bearing*(VERTEX*vec2(1.34,.67) + vec2(0.,.027));
	float fade = smoothstep(.015,.09,min(progress,1.-progress));
	tint = vec4(mix(vec3(.94,.84,.68),vec3(1.,1.,.98),seed),fade*COLOR.a*INSTANCE_CUSTOM.a);
}

void fragment() {
	COLOR = texture(TEXTURE,UV)*tint;
}
