shader_type canvas_item;
render_mode unshaded;

uniform float map_zoom = 1.0;
uniform vec2 map_offset = vec2(0.0);
uniform float sprite_size = 5.0;

void vertex() {
	VERTEX = VERTEX * map_zoom + map_offset + (UV - vec2(0.5)) * sprite_size;
}

void fragment() {
	COLOR = texture(TEXTURE, UV) * COLOR;
}
