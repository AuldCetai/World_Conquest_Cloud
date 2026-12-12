shader_type canvas_item;
render_mode unshaded;
varying vec4 tint;

void vertex() {
	float tile = floor(INSTANCE_CUSTOM.r + .5);
	vec2 local = vec2(UV.x, 1.0 - UV.y);
	UV = (local + vec2(mod(tile,4.0), floor(tile*.25))) * .25;
	tint = vec4(COLOR.rgb, COLOR.a * INSTANCE_CUSTOM.g);
}

void fragment() {
	COLOR = texture(TEXTURE, UV) * tint;
}
