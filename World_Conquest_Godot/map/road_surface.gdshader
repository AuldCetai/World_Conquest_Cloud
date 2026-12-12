shader_type canvas_item;
render_mode unshaded;
varying vec2 world_point;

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
}

void fragment() {
	float edge = length(UV);
	float grain = soil_grain(world_point * 2.7);
	// Worn soil blends into the verge; it is not an opaque painted ribbon.
	float feather = smoothstep(0.48 + grain * 0.08, 1.0, edge);
	COLOR.rgb *= mix(0.94, 1.04, grain);
	COLOR.a *= (1.0 - feather) * mix(0.70, 1.0, grain);
}
