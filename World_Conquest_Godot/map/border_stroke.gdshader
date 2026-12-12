shader_type canvas_item;
render_mode unshaded;

// Every original edge is one retained indexed quad. Extrusion happens on the
// GPU, keeping the authored screen-space widths during camera movement.
uniform vec4 stroke_color : source_color = vec4(0.2, 0.25, 0.25, 0.48);
uniform float stroke_width = 0.8;
uniform float view_zoom = 1.0;
uniform bool clip_inland_water = false;
uniform sampler2D land_coverage : repeat_disable, filter_linear;
uniform vec2 world_size = vec2(1.0);
varying vec2 world_position;
varying float edge_coordinate;

void vertex() {
	edge_coordinate = COLOR.r * 2.0 - 1.0;
	VERTEX += UV * (stroke_width * 0.5 + 1.0) / max(view_zoom, 0.01);
	world_position = VERTEX;
}

void fragment() {
	// Integrate the actual stroke over a pixel. A partially covered pixel
	// stays translucent even when its centre lies on a subpixel-wide edge.
	float half_width = stroke_width * 0.5;
	float offset = edge_coordinate * (half_width + 1.0);
	float pixel = clamp(0.5 * fwidth(offset), 0.5, 1.0);
	float overlap = min(half_width, offset + pixel) - max(-half_width, offset - pixel);
	float coverage = clamp(overlap / (2.0 * pixel), 0.0, 1.0);
	if (clip_inland_water) {
		coverage *= smoothstep(0.35, 0.65, texture(land_coverage, world_position / world_size).r);
	}
	COLOR = vec4(stroke_color.rgb, stroke_color.a * coverage);
}
