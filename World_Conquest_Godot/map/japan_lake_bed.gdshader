shader_type canvas_item;
render_mode unshaded;
#include "res://map/japan_shore_masks.gdshaderinc"

// The authored lake triangles define the shoreline. Sample existing land
// coverage at two footprints for a narrow reed bank and wider shallows.
uniform sampler2D land_coverage : repeat_disable, filter_linear_mipmap;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 world_size;
uniform float closeup = 0.0;
varying vec2 world;

void vertex() {
	world = VERTEX;
}

void fragment() {
	vec2 uv = world / world_size;
	vec2 variation = texture(grain, world / 57.0).rg - 0.5;
	float near_land = textureLod(land_coverage, shore_uv(uv,4), 1.6).r;
	float shelf = mix(textureLod(land_coverage, shore_uv(uv,8), 3.).r,
			textureLod(land_coverage, shore_uv(uv,16), 4.).r, .5);
	float bank = smoothstep(0.13, 0.68, near_land + variation.r * 0.19);
	float shallow = smoothstep(0.0, 0.53, shelf + variation.g * 0.13);
	vec3 bed = mix(vec3(0.205,0.411,0.492), vec3(0.32,0.56,0.565), shallow);
	vec3 reeds = mix(vec3(0.34,0.48,0.35), vec3(0.65,0.60,0.43), 0.53 + variation.g);
	if (closeup > 0.0) {
		// Still, translucent shelves under the shared moving surface.
		vec2 silt = texture(grain,world/16.0).rg - .5;
		float depth = textureLod(land_coverage,shore_uv(uv,16),4.7).r;
		float pale = smoothstep(.10,.52,depth+.11*variation.g+.046*silt.g);
		vec3 basin = mix(vec3(.135,.34,.43), vec3(.24,.50,.53), pale);
		basin = mix(basin,vec3(.39,.625,.56),shallow*(.84+.3*silt.r));
		bed = mix(bed,basin+.067*variation.r+.03*silt.g,closeup);
	}
	COLOR = vec4(mix(bed, reeds, bank * 0.86) + 0.035 * variation.r, 1.0);
}
