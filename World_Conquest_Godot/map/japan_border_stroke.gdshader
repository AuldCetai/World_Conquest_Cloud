shader_type canvas_item;
render_mode unshaded;

// Draw a fine ink line and its contrasting rim in a single pass. Attributes
// encode side, endpoint and the signed edge vector in map coordinates.
uniform vec4 stroke_color : source_color;
uniform vec4 rim_color : source_color = vec4(0.0);
uniform float stroke_width = 1.0;
uniform float rim_width = 0.0;
uniform float view_zoom = 1.0;
uniform bool clip_inland_water = false;
uniform bool outer_sectors = false;
uniform bool broad_chart = false;
uniform sampler2D land_coverage : repeat_disable, filter_linear;
uniform vec2 world_size = vec2(1.0);
varying vec2 world_position;
varying vec2 local_px;
varying flat float half_length;

void vertex() {
	float zoom = max(view_zoom, 0.01);
	vec2 signs = COLOR.rg * 2.0 - 1.0;
	float extent = length(UV);
	vec2 tangent = UV * signs.x / max(extent, 0.00001);
	vec2 normal = vec2(tangent.y, -tangent.x);
	half_length = extent * zoom * 0.5;
	float reach = stroke_width * 0.5 + rim_width + 0.85;
	// Limit overlap on the very short, dense edges of the archipelago.
	float cap = min(stroke_width * 0.5, half_length * 0.45);
	local_px = signs * vec2(reach, half_length + cap);
	VERTEX += (normal * local_px.x + tangent * signs.y * cap) / zoom;
	world_position = VERTEX;
}

float coverage(float radius, float offset, float pixel) {
	float overlap = min(radius, offset + pixel) - max(-radius, offset - pixel);
	return clamp(overlap / (2.0 * pixel), 0.0, 1.0);
}

void fragment() {
	float pixel = clamp(0.5 * fwidth(local_px.x), 0.5, 1.0);
	float cap = max(abs(local_px.y) - half_length, 0.0);
	float offset = length(vec2(local_px.x, cap));
	float radius = stroke_width * 0.5;
	float core = coverage(radius, offset, pixel);
	float ink = core * stroke_color.a;
	// Never wrap the rim around an endpoint: that would cross the next
	// segment's centre and make a continuous boundary look dashed.
	float rim = max(0.0, coverage(radius + rim_width, offset, pixel) - coverage(radius, abs(local_px.x), pixel)) * rim_color.a;
	rim *= 1.0 - smoothstep(0.0, 0.6, cap);
	float alpha = ink + rim;
	vec3 rgb = (stroke_color.rgb * ink + rim_color.rgb * rim) / max(alpha, 0.0001);
	// The original coverage texture ends at Tokara. Region edges are
	// already clipped to their own islands by the geometry baker.
	if (clip_inland_water && all(greaterThanEqual(world_position,vec2(0.))) && all(lessThan(world_position,world_size))) {
		alpha *= smoothstep(0.35, 0.65, texture(land_coverage, world_position / world_size).r);
	}
	// Sea sectors are useful locally. At chart scale their straight edges
	// would trace the rectangular bounds of the extra ocean panels.
	if (outer_sectors) {
		vec2 inside = min(world_position,world_size-world_position);
		if (min(inside.x,inside.y)*view_zoom < 1.5) {
			alpha *= smoothstep(1.65,3.5,view_zoom);
		}
	}
	if (broad_chart) {
		// Avoid a honeycomb at continental scale. Keep command outlines crisp.
		float detail = smoothstep(0.13, 1.42, view_zoom);
		alpha *= mix(rim_width > 0.0 ? 0.15 : 0.08, rim_width > 0.0 ? 0.76 : 0.94, detail);
	}
	COLOR = vec4(rgb, alpha);
}
