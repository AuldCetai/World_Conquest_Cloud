shader_type canvas_item;
render_mode unshaded;

uniform sampler2D game_screen : hint_screen_texture, filter_linear_mipmap, repeat_disable;

void fragment() {
	vec3 backdrop = textureLod(game_screen, SCREEN_UV, 2.0).rgb;
	COLOR = vec4(mix(backdrop, vec3(0.025, 0.047, 0.059), 0.85), 1.0);
}
