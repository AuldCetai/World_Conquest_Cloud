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
uniform bool frontier_chart = false;
uniform bool sea_chart = false;
uniform sampler2D land_coverage : repeat_disable, filter_linear;
uniform vec2 world_size = vec2(1.0);
varying vec2 world_position;
varying vec2 local_px;
varying flat float half_length;
varying flat float radius;
varying flat float trim;
varying flat float opacity;
varying flat vec4 edging;

void vertex() {
	float zoom = max(view_zoom, 0.01);
	vec2 signs = COLOR.rg * 2.0 - 1.0;
	float extent = length(UV);
	vec2 tangent = UV * signs.x / max(extent, 0.00001);
	vec2 normal = vec2(tangent.y, -tangent.x);
	half_length = extent * zoom * 0.5;
	radius = stroke_width * 0.5;
	trim = rim_width;
	edging = rim_color;
	opacity = 1.0;
	if (frontier_chart) {
		// A fixed 4px dark/light band obliterates a whole Japanese clan
		// on the atlas. Taper both pigments before the overview scale.
		float regional = smoothstep(0.06, 0.88, zoom);
		radius *= mix(0.55, 1.0, regional);
		trim *= mix(0.33, 1.0, regional);
		opacity = mix(0.82, 1.0, regional);
	} else if (broad_chart) {
		bool only_lines = rim_width > 0.0;
		float detail = smoothstep(0.12, 1.42, zoom);
		float near_view = smoothstep(0.55, 5.2, zoom);
		opacity = only_lines ? mix(0.23, 0.88, detail) : mix(0.025, 0.98, detail);
		if (!only_lines) {
			// A faint paper edge keeps dark-forest borders visible where
			// the tint alone would disappear against a shadowed hillside.
			radius += 0.075 * near_view;
			trim = 0.48 * near_view;
			edging = vec4(0.97, 0.88, 0.68, 0.18);
		}
	} else if (sea_chart) {
		opacity = mix(0.06, 0.84, smoothstep(0.2, 2.8, zoom));
	}
	float reach = radius + trim + 0.85;
	// Give sub-pixel island chains a fractional footprint instead of a
	// sequence of fully opaque dots when moving the camera.
	float cap = min(radius, max(0.48, half_length * 0.45));
	float span = half_length * 2.0;
	opacity *= clamp(span / (span + 2.0 * cap) + smoothstep(0.15, 1.55, span), 0.0, 1.0);
	local_px = signs * vec2(reach, half_length + cap);
	VERTEX += (normal * local_px.x + tangent * signs.y * cap) / zoom;
	world_position = VERTEX;
}

float coverage(float r, float offset, float pixel) {
	float overlap = min(r, offset + pixel) - max(-r, offset - pixel);
	return clamp(overlap / (2.0 * pixel), 0.0, 1.0);
}

void fragment() {
	float pixel = clamp(0.5 * fwidth(local_px.x), 0.5, 1.0);
	float cap = max(abs(local_px.y) - half_length, 0.0);
	float offset = length(vec2(local_px.x, cap));
	float core = coverage(radius, offset, pixel);
	float ink = core * stroke_color.a;
	// Never wrap the rim around an endpoint: that would cross the next
	// segment's centre and make a continuous boundary look dashed.
	float rim = max(0.0, coverage(radius + trim, offset, pixel) - coverage(radius, abs(local_px.x), pixel)) * edging.a;
	rim *= 1.0 - smoothstep(0.0, 0.6, cap);
	float alpha = ink + rim;
	vec3 rgb = (stroke_color.rgb * ink + edging.rgb * rim) / max(alpha, 0.0001);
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
	COLOR = vec4(rgb, alpha * opacity);
}
