shader_type canvas_item;
render_mode unshaded;

// Every original edge is one retained indexed quad. Extrusion happens on the
// GPU, keeping the authored screen-space widths during camera movement.
uniform vec4 stroke_color : source_color = vec4(0.2, 0.25, 0.25, 0.48);
uniform float stroke_width = 0.65;
uniform float view_zoom = 1.0;
varying float edge_coordinate;

void vertex() {
	edge_coordinate = COLOR.r * 2.0 - 1.0;
	VERTEX += UV * (stroke_width * 0.5 + 1.0) / max(view_zoom, 0.01);
}

void fragment() {
	float distance_from_center = abs(edge_coordinate) * (stroke_width * 0.5 + 1.0);
	float coverage = clamp(stroke_width * 0.5 + 1.0 - distance_from_center, 0.0, 1.0);
	COLOR = vec4(stroke_color.rgb, stroke_color.a * coverage);
}
