shader_type canvas_item;
render_mode unshaded;

uniform sampler2D macro_mask : filter_linear_mipmap, repeat_disable;
uniform sampler2D forest_texture : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D field_texture : source_color, filter_linear_mipmap, repeat_enable;
uniform vec2 world_size = vec2(3000.0, 2400.0);
uniform float tile_size = 48.0;
uniform float forest_opacity = 0.72;
uniform float field_opacity = 0.62;
uniform bool field_rotation_enabled = false;
uniform float view_zoom = 1.0;
varying vec4 draw_tint;

void vertex() {
	draw_tint = COLOR;
}

void fragment() {
	vec4 mask = texture(macro_mask, UV);
	vec2 world_uv = UV * world_size / max(tile_size, 1.0);
	vec4 forest = texture(forest_texture, world_uv);
	vec2 field_uv = world_uv;
	if (field_rotation_enabled) {
		float angle = -mask.b * 6.28318530718;
		vec2 direction = vec2(cos(angle), sin(angle));
		field_uv = mat2(direction, vec2(-direction.y, direction.x)) * world_uv;
	}
	vec4 field = texture(field_texture, field_uv);
	float object_trees = smoothstep(5.5, 8.0, view_zoom);
	float trees = mask.r * forest.a * forest_opacity * (1.0 - object_trees);
	float forest_floor = mask.r * object_trees * 0.10;
	float crops = mask.g * field.a * field_opacity;
	float coverage = trees + forest_floor + crops;
	vec3 pigment = (forest.rgb * trees + vec3(0.22, 0.28, 0.16) * forest_floor + field.rgb * crops) / max(coverage, 0.00001);
	// COLOR in fragment already includes the draw texture (our data mask).
	// Use the original vertex tint so mask RGB cannot recolour the artwork.
	COLOR = vec4(pigment, min(coverage, 1.0) * mask.a) * draw_tint;
}
