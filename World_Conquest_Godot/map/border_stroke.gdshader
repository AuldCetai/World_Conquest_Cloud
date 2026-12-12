shader_type canvas_item;
render_mode unshaded;

// Every original edge is one retained indexed quad. Extrusion happens on the
// GPU, keeping the authored screen-space widths during camera movement.
uniform vec4 stroke_color : source_color = vec4(0.2, 0.25, 0.25, 0.48);
uniform float stroke_width = 0.8;
uniform float view_zoom = 1.0;
varying float edge_coordinate;

void vertex() {
	edge_coordinate = COLOR.r * 2.0 - 1.0;
	VERTEX += UV * (stroke_width * 0.5 + 1.0) / max(view_zoom, 0.01);
}

void fragment() {
	// Integrate the actual stroke over a pixel. A partially covered pixel
	// stays translucent even when its centre lies on a subpixel-wide edge.
	float half_width = stroke_width * 0.5;
	float offset = edge_coordinate * (half_width + 1.0);
	float pixel = clamp(0.5 * fwidth(offset), 0.5, 1.0);
	float overlap = min(half_width, offset + pixel) - max(-half_width, offset - pixel);
	float coverage = clamp(overlap / (2.0 * pixel), 0.0, 1.0);
	COLOR = vec4(stroke_color.rgb, stroke_color.a * coverage);
}
