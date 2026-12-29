shader_type canvas_item;
render_mode unshaded;

uniform sampler2D terrain_background : filter_linear, repeat_disable;
uniform bool has_background = false;
uniform vec2 map_dimensions = vec2(3000.0, 2400.0);
uniform vec4 controller_color : source_color = vec4(0.5, 0.5, 0.5, 0.62);
uniform bool occupied = false;
uniform float relief_strength : hint_range(0.0, 1.0) = 0.78;
uniform float political_opacity : hint_range(0.0, 1.0) = 0.72;
uniform bool natural_political = false;
uniform bool tiled_paint = false;
uniform sampler2D province_palette : source_color, filter_nearest, repeat_disable;
varying vec2 world_point;

void vertex() {
	world_point = VERTEX;
}

void fragment() {
	vec4 paint = COLOR;
	vec4 control = controller_color;
	bool striped = occupied;
	if (tiled_paint) {
		// Preserve the atlas layer's zoom-dependent opacity.
		paint = COLOR * texture(province_palette, UV);
		control = texture(province_palette, UV + vec2(0.0, 0.5));
		striped = control.a > 0.0;
	}
	if (natural_political) {
		// Japan's continuous landscape is already drawn underneath. True alpha
		// lets it show through live legal/controller colours and occupation.
		if (striped) {
			// Anchor hatching to the terrain while keeping bands readable
			// between the archipelago overview and maximum settlement zoom.
			float pixel = max(fwidth(world_point.x), 0.00001);
			float period = clamp(11.0, 16.0 * pixel, 36.0 * pixel);
			float band = abs(fract((world_point.x - world_point.y) / period) - 0.5);
			float aa = pixel / period;
			paint = mix(paint, control, 1.0 - smoothstep(0.145 - aa, 0.145 + aa, band));
		}
		COLOR = paint;
	} else {
	if (striped && mod(world_point.x - world_point.y, 11.0) < 3.0) {
		paint = control;
	}
	// The relief mix and coefficients are the original v235 FILL_FRAGMENT.
	vec3 base = has_background ? texture(terrain_background, world_point / map_dimensions).rgb : paint.rgb;
	vec3 flat_color = mix(base, paint.rgb, paint.a);
	float relief = clamp(dot(base, vec3(0.299, 0.587, 0.114)) / 0.49, 0.88, 1.08);
	vec3 desaturated = mix(paint.rgb, vec3(dot(paint.rgb, vec3(0.299, 0.587, 0.114))), 0.12);
	vec3 illustrated = mix(base, desaturated, political_opacity) * relief;
	COLOR = vec4(mix(flat_color, illustrated, relief_strength), 1.0);
	}
}
