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
uniform bool close_detail = true;
uniform bool has_elevations = false;
uniform sampler2D elevations : filter_linear, repeat_disable;
uniform sampler2D land_noise : repeat_enable, filter_linear_mipmap;
varying vec2 world_point;
varying vec4 draw_tint;

void vertex() {
	world_point = VERTEX;
	draw_tint = COLOR;
}

void fragment() {
	// The Japan base is 4096 x 3277. Godot pads the last compressed block
	// to 3280 rows. Sample only the authored rows so the ground stays in
	// register with the lossless masks and coast. Raw JPGs have no padding.
	vec2 ground_uv = UV;
	if (textureSize(TEXTURE, 0) == ivec2(4096, 3280)) {
		ground_uv.y *= 3277.0 / 3280.0;
	}
	vec4 ground = texture(TEXTURE, ground_uv) * draw_tint;
	float lod = smoothstep(2.5, 7.0, view_zoom) * detail_strength;
	if (detail_enabled && lod > 0.001) {
		// Geographic imagery/masks are sampled without displacement. Only the
		// synthetic micro-material coordinates are perturbed, in fixed world
		// space, so camera motion cannot move the pattern over the landscape.
		vec2 map_uv = world_point / world_size;
		float coverage = texture(land_coverage, map_uv).r;
		float land = smoothstep(0.55, 0.95, coverage);
		// At mixed shore texels, green terrain can leak into the sea
		// and blue water into fields. The lossless coast mask disambiguates
		// these at close zoom without a second, uncompressed ground texture.
		float wet = smoothstep(.025,.15,ground.b-ground.r);
		float dry = smoothstep(-.04,.065,ground.g-ground.b);
		float vicinity = textureLod(land_coverage, map_uv, 3.0).r;
		float close = smoothstep(3.0,8.0,view_zoom) * smoothstep(.001,.08,min(vicinity,1.0-vicinity));
		ground.rgb = mix(ground.rgb, vec3(.296,.54,.56), dry*(1.0-coverage)*close);
		ground.rgb = mix(ground.rgb, vec3(.445,.49,.315), wet*land*close*.91);
		vec4 biome = texture(biome_mask, map_uv);
		vec2 variation = textureLod(micro_material, world_point / 83.0, 5.0).ra - vec2(0.5);
		vec2 primary_uv = world_point / world_tile_units + variation * 0.32;
		vec2 secondary_uv = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * world_point / (world_tile_units * 1.71) + vec2(0.17, 0.61);
		vec4 fine = texture(micro_material, primary_uv);
		vec4 second = texture(micro_material, secondary_uv);
		float grain = (fine.r - 0.5) * 0.34 + (second.r - 0.5) * 0.23;
		float micro_light = (fine.a - 0.5) * 0.30;
		vec3 soil = ground.rgb * (1.0 + grain + micro_light);
		float stones = smoothstep(0.18, 0.85, fine.g) * (0.68 - biome.g * 0.48 - biome.r * 0.20);
		vec3 stone = mix(ground.rgb, vec3(0.39, 0.40, 0.34), 0.35) * (0.86 + fine.a * 0.28);
		soil = mix(soil, stone, stones * 0.70);
		float low_grass = smoothstep(0.20, 0.85, fine.b) * (1.0 - biome.g * 0.75) * (1.0 - biome.r * 0.65);
		vec3 grass = mix(ground.rgb, vec3(0.24, 0.34, 0.12), 0.28) * (0.94 + fine.r * 0.10);
		soil = mix(soil, grass, low_grass * 0.58);
		if (close_detail && view_zoom > 7.0) {
			// Small folds in the terrain, lit from the same northwest as the
			// canopy. The underlying DEM still determines the main ridgelines.
			vec2 mass = texture(land_noise, world_point / 206.0).rg - .5;
			vec2 p = (world_point + 4.0*mass) / 91.0;
			vec2 folds = texture(land_noise, p).rg - .5;
			vec2 sun = vec2(.0036, .0048);
			vec2 slope = texture(land_noise,p+sun).rg - texture(land_noise,p-sun).rg;
			float humid = smoothstep(-.19,.25, mass.r - .6*mass.y + .57*folds.r + .27*folds.g);
			float hill = smoothstep(-.14,.28,mass.g + folds.r*.46 + biome.r*.47);
			vec3 pigment = mix(vec3(.71,.64,.37), vec3(.24,.38,.16), humid);
			float light = dot(slope, vec2(.75,.38)) * (.34+.73*hill);
			vec2 fleck = texture(land_noise, world_point / 17.0 + folds*.08).rg - .5;
			light += .135*fleck.y + .120*fleck.x + .21*folds.x;
			vec3 close_soil = mix(soil, pigment, .41) + vec3(light,light*.96,light*.75);
			close_soil += vec3(.40,.37,.31)*(grain+micro_light);
			float tuft = smoothstep(.19,.37,fleck.x+fleck.y*.44+folds.x*.31);
			close_soil = mix(close_soil, vec3(.33,.38,.16), .36 * tuft);
			if (has_elevations) {
				// Shade the actual local elevation grid. Slope samples are
				// softened at valley floors and much crisper above the tree line.
				vec2 point = map_uv + (folds*1.72 + fleck*.35) / world_size;
				vec2 stride = vec2(1.34,1.34) / world_size;
				float height = texture(elevations,point).r;
				vec2 grade = vec2(
					texture(elevations,point+vec2(stride.x,0.)).r - texture(elevations,point-vec2(stride.x,0.)).r,
					texture(elevations,point+vec2(0.,stride.y)).r - texture(elevations,point-vec2(0.,stride.y)).r
				);
				float rise = smoothstep(.015,.42,height);
				float exposed = smoothstep(.03,.126,length(grade) + .022*fleck.y) * (.44+.56*rise);
				float faces = dot(normalize(vec3(grade,.066)), normalize(vec3(.65,.8,.90)));
				float crag = .48 + .16*folds.r + .18*fleck.g + .13*fine.a;
				vec3 quartz = vec3(crag,crag-.018,crag-.078);
				close_soil = mix(close_soil, quartz, exposed*.80);
				close_soil = mix(close_soil,vec3(.80,.82,.77),smoothstep(.59,.79,height+fleck.g*.08)*.96);
				close_soil *= clamp(1.0+(faces-.66)*(.42+.35*rise),.49,1.39);
				close_soil += vec3(.115,.099,.085)*rise*(faces-.34);
			}
			soil = mix(soil, close_soil, smoothstep(7.,13.,view_zoom));
		}
		// Low-frequency DEM illumination and soil hue stay authoritative.
		COLOR = vec4(mix(ground.rgb, clamp(soil, vec3(0.0), vec3(1.0)), clamp(lod * land, 0.0, 1.0)), ground.a);
	} else {
		COLOR = ground;
	}
}
