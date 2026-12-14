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
uniform float detail_zoom = 1.0;
varying vec4 draw_tint;

void vertex() {
	draw_tint = COLOR;
}

void fragment() {
	vec4 mask = texture(macro_mask, UV);
	vec2 world_uv = UV * world_size / max(tile_size, 1.0);
	// Blue is a discrete parcel heading. Interpolating it at a levee spins
	// the entire world-space pattern and selects an excessively blurry mip.
	// Keep the filtered green coverage, and rotate the texel footprint too.
	vec2 dx = dFdx(world_uv);
	vec2 dy = dFdy(world_uv);
	vec4 forest = vec4(0.0);
	if (mask.r > 0.) {
		forest = textureGrad(forest_texture, world_uv, dx, dy);
	}
	vec4 field = vec4(0.0);
	if (mask.g > 0.001) {
		mat2 rotation = mat2(1.0);
		float levee = 0.0;
		if (field_rotation_enabled) {
			ivec2 cells = textureSize(macro_mask, 0);
			vec2 grid = UV * vec2(cells);
			ivec2 cell = clamp(ivec2(grid), ivec2(0), cells - ivec2(1));
			float turns = texelFetch(macro_mask, cell, 0).b;
			float angle = -turns * 6.28318530718;
			vec2 direction = vec2(cos(angle), sin(angle));
			rotation = mat2(direction, vec2(-direction.y, direction.x));
			// At a boundary, taper crop-row contrast towards the average
			// dry stubble colour rather than exposing the political fill.
			float change = abs(turns - mask.b) * 255.0;
			levee = smoothstep(0.22, 0.95, change) * smoothstep(3.0, 8.0, view_zoom);
		}
		field = textureGrad(field_texture, rotation * world_uv, rotation * dx, rotation * dy);
		field.rgb = mix(field.rgb, vec3(0.55, 0.51, 0.23), levee * 0.58);
	}
	float object_trees = smoothstep(5.5, 8.0, detail_zoom);
	float trees = mask.r * forest.a * forest_opacity * (1.0 - object_trees);
	// The same mottled material fades into low, shaded undergrowth as
	// the individual canopy objects become visible.
	float forest_floor = mask.r * object_trees * 0.19;
	vec3 floor_tint = mix(vec3(0.22, 0.26, 0.14), forest.rgb, 0.44);
	// The separate paddies have their own sunlit ridges at street scale.
	// Tone down the generic rows beneath them as they come into view.
	float crops = mask.g * field.a * field_opacity * (1.-.56*smoothstep(7.,12.,detail_zoom));
	float coverage = trees + forest_floor + crops;
	vec3 pigment = (forest.rgb * trees + floor_tint * forest_floor + field.rgb * crops) / max(coverage, 0.00001);
	// COLOR in fragment already includes the draw texture (our data mask).
	// Use the original vertex tint so mask RGB cannot recolour the artwork.
	COLOR = vec4(pigment, min(coverage, 1.0) * mask.a) * draw_tint;
}
