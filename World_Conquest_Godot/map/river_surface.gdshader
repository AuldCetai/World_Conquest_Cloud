shader_type canvas_item;
render_mode unshaded;

void fragment() {
	// Strip vertices carry signed cross-stream distance; circular end caps
	// carry their radial position. Derivatives keep both edges clean at 16x.
	float edge = length(UV);
	float antialias = max(fwidth(edge), 0.0001);
	COLOR.a *= 1.0 - smoothstep(1.0 - antialias, 1.0, edge);
}
