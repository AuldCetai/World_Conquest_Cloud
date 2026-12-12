shader_type canvas_item;
render_mode unshaded;
varying vec4 instance_tint;
void vertex() {
	float cell = floor(INSTANCE_CUSTOM.r + 0.5);
	UV = (UV + vec2(mod(cell, 4.0), floor(cell / 4.0))) * 0.25;
	instance_tint = COLOR;
}
void fragment() {
	COLOR = texture(TEXTURE, UV) * instance_tint;
}
