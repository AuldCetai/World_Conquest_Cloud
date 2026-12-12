shader_type canvas_item;
render_mode unshaded;

uniform sampler2D micro_material : filter_linear_mipmap, repeat_enable;
uniform sampler2D land_coverage : filter_linear_mipmap, repeat_disable;
uniform sampler2D biome_mask : filter_linear_mipmap, repeat_disable;
uniform vec2 world_size = vec2(3000.0, 2400.0);
uniform float world_tile_units = 16.0;
uniform float view_zoom = 1.0;
uniform float detail_strength = 1.0;
uniform bool detail_enabled = true;
varying vec2 world_point;

void vertex() {
	world_point = VERTEX;
}

void fragment() {
	vec4 ground = COLOR;
	float lod = smoothstep(2.5, 8.0, view_zoom) * detail_strength;
	if (detail_enabled && lod > 0.001) {
		// Geographic imagery/masks are sampled without displacement. Only the
		// synthetic micro-material coordinates are perturbed, in fixed world
		// space, so camera motion cannot move the pattern over the landscape.
		vec2 map_uv = world_point / world_size;
		float land = smoothstep(0.55, 0.95, texture(land_coverage, map_uv).r);
		vec4 biome = texture(biome_mask, map_uv);
		vec2 variation = textureLod(micro_material, world_point / 83.0, 5.0).rb - vec2(0.5);
		vec2 primary_uv = world_point / world_tile_units + variation * 0.32;
		vec2 secondary_uv = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * world_point / (world_tile_units * 1.71) + vec2(0.17, 0.61);
		vec4 fine = texture(micro_material, primary_uv);
		vec4 second = texture(micro_material, secondary_uv);
		float grain = (fine.r - 0.5) * 0.25 + (second.r - 0.5) * 0.12;
		float micro_light = (fine.a - 0.5) * 0.24;
		vec3 soil = ground.rgb * (1.0 + grain + micro_light);
		float stones = smoothstep(0.18, 0.85, fine.g) * (0.62 - biome.g * 0.48 - biome.r * 0.20);
		vec3 stone = mix(ground.rgb, vec3(0.39, 0.40, 0.34), 0.35) * (0.86 + fine.a * 0.28);
		soil = mix(soil, stone, stones * 0.70);
		float low_grass = smoothstep(0.20, 0.85, fine.b) * (1.0 - biome.g * 0.75) * (1.0 - biome.r * 0.65);
		vec3 grass = mix(ground.rgb, vec3(0.24, 0.34, 0.12), 0.28) * (0.94 + fine.r * 0.10);
		soil = mix(soil, grass, low_grass * 0.42);
		// Low-frequency DEM illumination and soil hue stay authoritative.
		COLOR = vec4(mix(ground.rgb, clamp(soil, vec3(0.0), vec3(1.0)), clamp(lod * land, 0.0, 1.0)), ground.a);
	} else {
		COLOR = ground;
	}
}
