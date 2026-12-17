shader_type canvas_item;
render_mode unshaded;

uniform float map_zoom = 1.0;
uniform vec2 map_offset = vec2(0.0);
uniform bool capital = false;
uniform bool illustrated = false;
uniform bool regional = false;
uniform sampler2D compounds : source_color, filter_linear_mipmap, repeat_disable;
varying vec3 court;
// Local coordinates, relative importance and distant town opacity.
varying vec4 town;

void vertex() {
	town = vec4(0.0);
	court = vec3(0.);
	vec2 center = VERTEX * map_zoom + map_offset;
	if (illustrated) {
		vec2 info = floor(UV * 0.5);
		vec2 corner = UV - 2.0 * info;
		float layout_row = 2.0 * floor(info.y / 8.0) + (capital ? 1.0 : 0.0);
		float orientation = mod(info.y, 8.0);
		float angle = (mod(orientation, 4.0) - 1.5) * 0.31;
		vec2 axis = vec2(cos(angle), sin(angle));
		vec2 local = corner - vec2(0.5);
		if (orientation >= 4.0) local.x = -local.x;
		local = mat2(axis, vec2(-axis.y, axis.x)) * local;
		float level = info.x;
		float tier = step(3.0, level) + step(6.0, level) + step(10.0, level);
		float base_size = capital ? clamp(14.0 + 9.0 * map_zoom, 14.0, 164.0)
		                          : clamp(9.0 + 7.5 * map_zoom, 10.0, 135.0);
		float growth = 1.0 + 0.015 * min(level, 40.0);
		// The entire rotated square stays inside this site's inscribed circle,
		// even on small islands or along an inlet.
		float max_width = 1.4142 * COLOR.r * (255.0 / 8.0) * map_zoom;
		// At low development use more of the site's safe land area as well.
		// Small coastal towns can still grow all the way to the inscribed limit.
		float occupied = mix(0.78125, 1.0, min(level, 40.0) / 40.0);
		// On the surveyed island pads, use the whole safe disk. The furthest
		// opaque roof in all 32 cells is .43 of the sprite width from centre.
		if (COLOR.g < .001) occupied = mix(1.40, 1.58, min(level,40.)/40.);
		if (regional) {
			// A capital reads from farther away than a small hamlet. Never
			// enlarge its footprint beyond the precomputed dry ground.
			float rank = min(1.0, (capital ? 0.68 : 0.0) + level * 0.05);
			float start = mix(0.85, 0.42, rank);
			float weight = smoothstep(start, start + 0.75, map_zoom)
			             * (1.0 - smoothstep(2.5, 5.2, map_zoom));
			// Outer transparent corners may extend outside the clearance,
			// but all visible roof pixels stay inside the inscribed circle.
			occupied = mix(occupied, 1.36, weight * (0.43 + 0.57 * rank));
			base_size *= 1.0 + weight * (0.28 + 0.37 * rank);
			town = vec4(corner - 0.5, rank, weight);
			// Only the hand-selected mainland lots have a blue channel ID.
			if (COLOR.b < .5) {
				court.xy = (corner + vec2(tier,round(COLOR.b*255.))) / 4.;
				court.z = smoothstep(2.6,5.5,map_zoom);
				float surveyed = round(COLOR.g*255.) / 8. * map_zoom;
				occupied = min(occupied,surveyed / max(.001,max_width));
			}
		}
		VERTEX = center + local * min(1.25 * base_size * growth, max_width * occupied);
		COLOR = vec4(1.0);
		UV = (corner + vec2(tier, layout_row)) / vec2(4.0, 8.0);
	} else {
		VERTEX = center + (UV - vec2(0.5)) * (capital ? 9.0 : 5.0);
	}
}

void fragment() {
	if (court.z > .001) COLOR = mix(COLOR,texture(compounds,court.xy),court.z);
	if (!illustrated) COLOR *= texture(TEXTURE, UV);
	if (town.w > 0.0) {
		// In the regional view each roof is only a pixel or two wide. Use
		// the silhouette of the matching layout to suggest the surrounding
		// streets, leaving the actual tile, tier and orientation intact.
		vec2 district_uv = vec2((3.0 + town.x + 0.5) * 0.25, UV.y);
		vec4 roofs = texture(TEXTURE, district_uv);
		vec2 yard = town.xy * vec2(0.92, 1.15);
		float falloff = 1.0 - smoothstep(0.22, 0.46, length(yard));
		float influence = town.w * (0.85 + 0.15 * town.z);
		float ink = smoothstep(0.055, 0.64, roofs.a);
		float base = falloff * (0.39 + ink * 0.58);
		float alpha = influence * max(base, ink * (0.50 + 0.44 * town.z));
		vec3 tiles = clamp((roofs.rgb - 0.37) * 1.32 + vec3(0.40, 0.37, 0.35), 0.08, 0.90);
		vec3 ground = mix(vec3(0.60, 0.50, 0.34), tiles, ink);
		float behind = alpha * (1.0 - COLOR.a);
		float coverage = COLOR.a + behind;
		COLOR = vec4((COLOR.rgb * COLOR.a + ground * behind) / max(coverage, 0.0001), coverage);
		COLOR.rgb = mix(COLOR.rgb, clamp((COLOR.rgb-.35)*1.25+.36,.10,.85),town.w);
		COLOR.a *= 1.-smoothstep(.49,.516,length(town.xy))*town.w;
	}
}
