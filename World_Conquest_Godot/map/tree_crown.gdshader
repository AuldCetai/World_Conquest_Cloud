shader_type canvas_item;
render_mode unshaded;
varying vec4 instance_tint;
varying vec2 canopy;
void vertex() {
	float cell = floor(INSTANCE_CUSTOM.r + 0.5);
	// The QuadMesh's vertical UV points against the local Y axis. Restore
	// that axis before applying the random bearing so light stays map-fixed.
	vec2 axis = INSTANCE_CUSTOM.gb;
	canopy = mat2(axis, vec2(-axis.y, axis.x)) * ((UV - 0.5) * vec2(2.0, -2.0));
	UV = (UV + vec2(mod(cell, 4.0), floor(cell / 4.0))) * 0.25;
	instance_tint = COLOR;
}
void fragment() {
	// Keep small lobes distinct in the lower mip levels. The soft contact
	// shade stays inside the same quad and needs no additional texture read.
	vec4 leaves = texture(TEXTURE, UV, -0.25);
	vec2 sun = vec2(-0.60, -0.80);
	float light = dot(canopy, sun);
	leaves.rgb *= 1.04 + 0.21 * light;
	leaves.rgb += vec3(0.052, 0.058, 0.016) * smoothstep(-0.16, 0.67, light);
	vec2 offset = canopy + 0.10 * sun;
	float shade = 0.20 * (1.0 - smoothstep(0.43, 0.81, dot(offset, offset)));
	float alpha = leaves.a + (1.0 - leaves.a) * shade;
	vec3 tint = mix(vec3(0.08, 0.11, 0.045), leaves.rgb, leaves.a / max(alpha, 0.0001));
	COLOR = vec4(tint, alpha) * instance_tint;
}
