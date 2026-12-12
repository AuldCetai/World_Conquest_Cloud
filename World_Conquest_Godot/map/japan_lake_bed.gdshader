shader_type canvas_item;
render_mode unshaded;

// The authored lake triangles define the shoreline. Sample existing land
// coverage at two footprints for a narrow reed bank and wider shallows.
uniform sampler2D land_coverage : repeat_disable, filter_linear_mipmap;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 world_size;
varying vec2 world;

void vertex() {
	world = VERTEX;
}

void fragment() {
	vec2 uv = world / world_size;
	vec2 variation = texture(grain, world / 57.0).rg - 0.5;
	float near_land = textureLod(land_coverage, uv, 1.6).r;
	float shelf = textureLod(land_coverage, uv, 3.5).r;
	float bank = smoothstep(0.13, 0.68, near_land + variation.r * 0.19);
	float shallow = smoothstep(0.0, 0.53, shelf + variation.g * 0.13);
	vec3 bed = mix(vec3(0.205,0.411,0.492), vec3(0.32,0.56,0.565), shallow);
	vec3 reeds = mix(vec3(0.34,0.48,0.35), vec3(0.65,0.60,0.43), 0.53 + variation.g);
	COLOR = vec4(mix(bed, reeds, bank * 0.86) + 0.035 * variation.r, 1.0);
}
