shader_type canvas_item;
render_mode unshaded;
#include "res://map/japan_shore_masks.gdshaderinc"

uniform sampler2D micro_material : filter_linear_mipmap, repeat_enable;
uniform sampler2D land_coverage : filter_linear_mipmap, repeat_disable;
uniform sampler2D biome_mask : filter_linear_mipmap, repeat_disable;
uniform vec2 world_size = vec2(3000.0, 2400.0);
uniform float world_tile_units = 16.0;
uniform float view_zoom = 1.0;
uniform float detail_strength = 1.0;
uniform bool detail_enabled = true;
uniform bool opaque_atlas = false;
uniform bool close_detail = true;
uniform bool has_elevations = false;
uniform sampler2D elevations : filter_linear, repeat_disable;
uniform sampler2D land_noise : repeat_enable, filter_linear_mipmap;
uniform sampler2D meadow : repeat_enable, filter_linear_mipmap;
uniform bool preview_fx = true;
uniform bool has_meadow = false;
uniform sampler2D understory : filter_linear, repeat_disable;
uniform sampler2D brush : source_color, filter_linear_mipmap, repeat_enable;
uniform bool has_understory = false;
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
	bool detail = detail_enabled && lod > .001;
	bool darken = detail_enabled && close_detail && view_zoom < 14.;
	vec2 map_uv = world_point / world_size;
	float coverage = 0.;
	if (darken || detail) coverage = texture(land_coverage, map_uv).r;
	if (darken) {
		// Darken the open sea below the independent live waves. Preserve
		// light coastal shallows and the familiar water colour at close range.
		float water = 1.-smoothstep(.05,.81,coverage);
		float amount = water*(1.-smoothstep(4.,14.,view_zoom));
		ground.rgb = mix(ground.rgb,ground.rgb*vec3(.56,.69,.70)+vec3(.008,.038,.025),amount);
	}
	// Deep water has no soil or shore tint. At full atlas opacity its land
	// mask (including mip bias) also completely covers the interior. Leave
	// all mixed shore neighbourhoods and zoom transitions on the full path.
	float vicinity = 0.;
	if (detail) vicinity = textureLod(land_coverage, shore_uv(map_uv,8), 3.0).r;
	bool obscured = false;
	if (detail && opaque_atlas) {
		obscured = texture(land_coverage,map_uv,-.18).r >= .81 && vicinity >= .999;
	}
	if (detail && !obscured && (coverage > 0. || vicinity > 0.)) {
		// In the original terrain bake a few interior province seams were
		// antialiased as half-water pixels. Fill those hairlines from nearby
		// soil only where the wider neighbourhood is almost entirely dry.
		if (preview_fx && close_detail && vicinity > .18 && coverage < .997) {
			// Match the ocean mask even where an interior edge is one fully
			// transparent texel wide. Narrow channels stay open on wet banks.
			float local = textureLod(land_coverage,shore_uv(map_uv,4),1.66).r;
			float seam = max(smoothstep(.635,.765,local),smoothstep(.69,.85,vicinity))
					*smoothstep(4.,8.,view_zoom)*smoothstep(.18,.41,vicinity);
			ground.rgb = mix(ground.rgb, textureLod(TEXTURE,ground_uv,2.).rgb*draw_tint.rgb,
					seam*smoothstep(.002,.25,1.-coverage));
			coverage = mix(coverage,1.,seam);
		}
		float land = smoothstep(0.55, 0.95, coverage);
		// At mixed shore texels, green terrain can leak into the sea
		// and blue water into fields. The lossless coast mask disambiguates
		// these at close zoom without a second, uncompressed ground texture.
		float wet = smoothstep(.025,.15,ground.b-ground.r);
		float dry = smoothstep(-.04,.065,ground.g-ground.b);
		float close = smoothstep(3.0,8.0,view_zoom) * smoothstep(.001,.08,min(vicinity,1.0-vicinity));
		float wet_side = mix(1.-coverage,shore_wet(coverage),close_detail ? smoothstep(4.,8.,view_zoom) : 0.);
		ground.rgb = mix(ground.rgb, vec3(.296,.54,.56), dry*wet_side*close);
		ground.rgb = mix(ground.rgb, vec3(.445,.49,.315), wet*land*close*.91);
		vec4 biome = texture(biome_mask, map_uv);
		// A narrow cape can be smaller than a texel of the base painting.
		// Use the surveyed land coverage to recover the back of the beach.
		if (close_detail) {
			float bleed = smoothstep(.042,.153,ground.b-ground.r)*smoothstep(.76,.985,coverage);
			ground.rgb = mix(ground.rgb,vec3(.46,.51,.302),bleed);
		}
		vec2 variation = textureLod(micro_material, world_point / 83.0, 5.0).ra - vec2(0.5);
		vec2 primary_uv = world_point / world_tile_units + variation * 0.32;
		vec2 secondary_uv = mat2(vec2(0.8, 0.6), vec2(-0.6, 0.8)) * world_point / (world_tile_units * 1.71) + vec2(0.17, 0.61);
		vec4 fine = texture(micro_material, primary_uv);
		vec4 second = texture(micro_material, secondary_uv);
		float grain = (fine.r - 0.5) * 0.34 + (second.r - 0.5) * 0.23;
		float micro_light = (fine.a - 0.5) * 0.30;
		vec3 soil = ground.rgb * (1.0 + .71*grain + .65*micro_light);
		// Subdue the baked lowland shadows when 3D-looking crowns and fields
		// acquire their own shade. Keep the warm and cool zones of the DEM.
		if (close_detail) {
			float base_tone = dot(ground.rgb,vec3(.29,.57,.14));
			soil += (.441-base_tone)*.22*smoothstep(4.,8.,view_zoom);
		}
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
			float light = dot(slope, vec2(.75,.38)) * (.14+.39*hill);
			vec2 fleck = texture(land_noise, world_point / 17.0 + folds*.08).rg - .5;
			light += .048*fleck.y + .042*fleck.x + .069*folds.x;
			vec3 close_soil = mix(soil, pigment, .28) + vec3(light,light*.96,light*.75);
			close_soil += vec3(.10,.10,.08)*(grain+micro_light);
			float tuft = smoothstep(.19,.37,fleck.x+fleck.y*.44+folds.x*.31);
			close_soil = mix(close_soil, vec3(.33,.38,.16), .19 * tuft);
			if (has_elevations) {
				// Shade the actual local elevation grid. Slope samples are
				// softened at valley floors and much crisper above the tree line.
				vec2 point = map_uv + (folds*.68 + fleck*.14) / world_size;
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
				close_soil *= clamp(1.0+(faces-.66)*(.27+.38*rise),.58,1.34);
				close_soil += vec3(.115,.099,.085)*rise*(faces-.34);
				if (preview_fx && has_meadow) {
					// Under the treeline, break up the soft broad elevation grid
					// with banks, hollows and catches of light on dry meadow.
					// Both relief layers stay north-west lit. A rotated sample
					// affects moisture & pigment only, never the light direction.
					vec2 ground_p = world_point + mass*1.45 + folds*.23;
					vec4 field = texture(meadow,ground_p/58.0);
					vec2 weave = mat2(vec2(.8,.6),vec2(-.6,.8))*ground_p;
					vec4 clump = texture(meadow,weave/31.5 + .014*mass);
					float ridge = (field.g-.50)*.82 + .28*(clump.b-.50);
					float exposure = smoothstep(.003,.084,length(grade)+.012*rise);
					float pasture = 1.0 - .78*biome.g;
					float cover = smoothstep(.24,.47,field.b + .21*clump.b - .2*ridge);
					float dew = smoothstep(-.25,.25, .6*(humid-.5)-.50*ridge
							+ .56*(field.b-.5) + .36*(clump.g-.5) - .08*exposure);
					vec3 straw = mix(vec3(.44,.399,.238),vec3(.764,.67,.382),clump.b);
					vec3 fern = mix(vec3(.31,.44,.183),vec3(.166,.295,.178),biome.r);
					vec3 glade = mix(straw,fern,dew);
					float rock = smoothstep(.48,.93, exposure*.68 + .48*ridge + .22*fine.g);
					glade = mix(glade,vec3(.503,.453,.338),rock);
					vec3 meadow_ground = mix(close_soil,glade,(.14+.15*cover)*pasture);
					// Place fine dry grasses in banks, rather than uniform screen grain.
					float tuft_light = field.a-.50;
					float chaff = smoothstep(.59,.87,clump.a+.26*ridge+.21*(field.b-.5));
					float beam = field.r-.57;
					float shade = (.115+.045*hill+.095*exposure)*beam + .048*ridge;
					shade += (.052+.066*cover)*tuft_light + .049*(chaff-.15);
					vec3 reflected = mix(vec3(.72,.86,.92), vec3(1.,.945,.684),smoothstep(-.10,.10,shade));
					meadow_ground += reflected*shade*pasture;
					meadow_ground += vec3(.039,.028,.005)*chaff*pasture;
					// Protect shore blends, high alpine snow, farmland and the
					// underlying terrain immediately under the mountain tiles.
					float meadow_mix = smoothstep(.71,.99,coverage)*(1.-smoothstep(.20,.42,height));
					close_soil = mix(close_soil,meadow_ground,meadow_mix);
					if (has_understory) {
						// Match the floor to the real tree stands. A slightly warped
						// footprint softens their edge at individual crown scale.
						vec2 grove_uv = map_uv+(fleck*.69+(clump.rg-.5)*.17)/world_size;
						float trees = texture(understory,grove_uv).r;
						float shield = smoothstep(.63,.99,coverage)*(1.-smoothstep(.29,.62,height));
						float thicket = smoothstep(.022,.49,trees+.036*biome.r-.012+.07*fleck.y);
						float slopewood = smoothstep(.05,.42,biome.r+.17*mass.x-.16*biome.g);
						float stand = clamp(.30*slopewood + .85*thicket,0.,1.);
						vec2 leaf_uv = (world_point + 1.65*folds + 3.6*mass)/31.;
						vec3 leaves = texture(brush,leaf_uv).rgb;
						float dawn = clamp(.49+.66*field.g+.18*ridge+.10*fleck.x,.38,1.08);
						vec3 moss = mix(vec3(.29,.414,.16),vec3(.108,.236,.145),.31+.59*thicket);
						vec3 coppice = mix(moss,leaves*vec3(.76,.90,.72),.49);
						coppice = coppice*(.83+.22*faces+.25*(dawn-.77)) + .049*beam+.058*fleck.y;
						vec3 paddock = mix(vec3(.70,.614,.31),vec3(.315,.477,.183),dew);
						float growth = smoothstep(-.25,.25,folds.x-.36*mass.x-.3*field.b+.12);
						paddock += (.092*ridge+.046*tuft_light+.054*fleck.x)*vec3(1.,.94,.57);
						vec3 lowland = mix(close_soil,paddock,(.24+.15*biome.g)*(.68+.32*growth));
						lowland *= vec3(1.,1.014,.92);
						lowland = mix(lowland,coppice,stand*.81);
						close_soil = mix(close_soil, lowland, shield);
					}
				}
			}
			soil = mix(soil, close_soil, smoothstep(7.,13.,view_zoom));
		}
		// Low-frequency DEM illumination and soil hue stay authoritative.
		COLOR = vec4(mix(ground.rgb, clamp(soil, vec3(0.0), vec3(1.0)), clamp(lod * land, 0.0, 1.0)), ground.a);
	} else {
		COLOR = ground;
	}
}
