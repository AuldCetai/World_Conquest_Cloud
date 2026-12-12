shader_type canvas_item;
render_mode unshaded;

uniform float map_zoom = 1.0;
uniform vec2 map_offset = vec2(0.0);
uniform bool capital = false;
uniform bool illustrated = false;

void vertex() {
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
		VERTEX = center + local * min(1.25 * base_size * growth, max_width * occupied);
		COLOR = vec4(1.0);
		UV = (corner + vec2(tier, layout_row)) / vec2(4.0, 8.0);
	} else {
		VERTEX = center + (UV - vec2(0.5)) * (capital ? 9.0 : 5.0);
	}
}

void fragment() {
	if (!illustrated) COLOR *= texture(TEXTURE, UV);
}
