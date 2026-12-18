shader_type canvas_item;
render_mode unshaded;

uniform sampler2D corner : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D silk : source_color, filter_linear_mipmap, repeat_disable;
uniform vec2 center;
uniform vec2 half_size;
uniform float rail;
varying vec2 point;

void vertex() {
	point = VERTEX - center;
}

// Triangle wave for seamless back-and-forth sampling of an arbitrary strip.
float mirror(float x) {
	return 1.0 - abs(fract(x * 0.5) * 2.0 - 1.0);
}

vec3 timber(vec2 inset) {
	// Source is a single top-left joint. The two bevels end at x=371,
	// y=381. Keep its flower and fittings intact, extend only bare grain.
	vec2 pixel = vec2(30.0) + inset * vec2(341.0, 351.0) / rail;
	if (pixel.x > 792.0) pixel.x = 792.0 + 450.0 * mirror((pixel.x - 792.0) / 1180.0);
	if (pixel.y > 792.0) pixel.y = 792.0 + 450.0 * mirror((pixel.y - 792.0) / 1360.0);
	vec3 wood = texture(corner, pixel / 1254.0, -0.75).rgb;
	// A little reflected light on gold at overview scale.
	float fillet = min(inset.x, inset.y) / rail;
	float glint = 1.0 - smoothstep(0.0, 0.045, abs(fillet - 0.945));
	return wood * vec3(0.96, 0.95, 0.96) + vec3(0.24, 0.18, 0.085) * glint;
}

vec3 desktop(vec2 inset) {
	// The prop groups sit to either side. Use the clear stripe down the
	// centre of the same silk for all further cloth, even on ultrawide views.
	float scale = half_size.y * 1.64;
	vec2 p = point / scale;
	vec2 weave = vec2(0.39 + 0.21 * mirror(p.x / 0.21), mirror(p.y + 0.57));
	vec3 fabric = texture(silk, weave).rgb;
	vec2 uv = vec2(0.5 + sign(point.x) * (0.075 - inset.x / scale), p.y + 0.57);
	float spread = -inset.x / scale;
	float fade_x = smoothstep(0.0, 0.05, spread) * (1.0 - smoothstep(0.37, 0.425, spread));
	float fade_y = smoothstep(0.0, 0.065, uv.y) * (1.0 - smoothstep(0.92, 1.0, uv.y));
	vec3 desk = mix(fabric, texture(silk, uv, -0.42).rgb, fade_x * fade_y);
	// The raised board throws its shadow towards the lower right.
	vec2 distance_to_board = abs(point - rail * vec2(0.10, 0.16)) - half_size;
	float d = length(max(distance_to_board, vec2(0.0))) / rail;
	float shade = 0.32 + 0.68 * smoothstep(0.0, 1.4, d);
	return desk * shade * (1.0 - 0.62 * smoothstep(0.28, 0.78, length(max(-inset,vec2(0.0))) / scale));
}

void fragment() {
	vec2 inset = half_size - abs(point);
	float edge = min(inset.x, inset.y);
	if (edge < 0.0) {
		COLOR = vec4(desktop(inset), 1.0);
	} else if (edge < rail) {
		COLOR = vec4(timber(inset), 1.0);
	} else {
		float depth = (edge - rail) / rail;
		float shade = 0.52 * (1.0 - smoothstep(0.0, 0.38, depth));
		shade += 0.36 * (1.0 - smoothstep(0.0, 0.06, depth));
		COLOR = vec4(0.025, 0.012, 0.009, shade);
	}
}
