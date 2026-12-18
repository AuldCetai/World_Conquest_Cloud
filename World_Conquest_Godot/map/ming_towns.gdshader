shader_type canvas_item;
render_mode unshaded;
uniform sampler2D flecks : repeat_enable, filter_linear_mipmap;
varying vec2 tile_point;

void vertex() {
	tile_point = VERTEX;
}

void fragment() {
	// Mesh vertices are in map units. Atlas quads use local rotated frames.
	// Keep bridge details, roof tiles and their transparent fringes intact.
	if (TEXTURE_PIXEL_SIZE.x>.5 && tile_point.x < -400.) {
		vec2 sun = texture(flecks,tile_point/8.5).rg-.5;
		vec2 grit = texture(flecks,tile_point/1.49).rg-.5;
		float occlusion = smoothstep(.042,.35,.74*sun.x+.53*grit.y);
		float grain = .12*sun.y+.24*grit.r;
		COLOR.rgb *= 1.+grain-.18*occlusion;
		COLOR.a *= clamp(.91+.30*grit.y+.17*sun.y,.66,1.);
	}
}
