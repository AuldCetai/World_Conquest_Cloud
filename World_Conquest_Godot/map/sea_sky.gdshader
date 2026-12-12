shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform vec2 world_size;
uniform float view_zoom = 1.0;
uniform bool natural_shoreline = false;

// The low-frequency field moves with the wind, independent of the camera.
// Integer-period velocities meet again at Godot's hourly TIME rollover.
float vapour(vec2 p, float hour) {
	vec2 advected = p / 1500.0 - vec2(hour, 0.0);
	vec2 curl = texture(pattern, advected * 2.0 + vec2(0.35, 0.16)).rg - 0.5;
	float bulk = texture(pattern, advected + 0.063 * curl).r;
	float billows = texture(pattern, p / 345.0 - vec2(4.0, 1.0) * hour + 0.09 * curl).g;
	return 0.75 * bulk + 0.25 * billows;
}

void fragment() {
	vec2 p = UV * world_size;
	float hour = TIME / 3600.0;
	float sea = 1.0 - smoothstep(0.12, 0.88, texture(TEXTURE, UV).r);
	float cloud_lod = 1.0 - smoothstep(0.80, 1.85, view_zoom);
	vec3 rgb = vec3(0.64, 0.83, 0.82);
	float alpha = 0.0;
	if (sea > 0.001) {
		float shore = natural_shoreline ? 0.0 : smoothstep(0.006, 0.48, textureLod(TEXTURE, UV, 3.4).r);
		vec2 wind = vec2(0.88 * p.x + 0.47 * p.y, -0.47 * p.x + 0.88 * p.y);
		float shoals = texture(pattern, p / 148.0 - vec2(4.0, 1.0) * hour).g;
		float swell = texture(pattern, wind / vec2(113.0, 32.0) - vec2(3.0, 13.0) * hour).g;
		float turns = wind.y * 0.27 + shoals * 1.4 - 291.0 * hour;
		float crest = sin(6.2831853 * turns);
		float fine = 1.0 - smoothstep(0.16, 0.46, fwidth(turns));
		float glint = smoothstep(0.69, 0.99, crest) * smoothstep(0.45, 0.76, swell) * fine;
		alpha = sea * (0.014 + 0.032 * swell + 0.12 * glint + shore * (0.045 + 0.11 * glint));

	}
	if (cloud_lod > 0.001) {
		float density = vapour(p, hour);
		float cloud = smoothstep(0.59, 0.80, density) * cloud_lod;
		float shadow = smoothstep(0.60, 0.80, vapour(p - vec2(12., 9.), hour)) * 0.12 * cloud_lod;
		float cover = cloud * 0.37;
		vec3 light = mix(vec3(0.74, 0.80, 0.81), vec3(0.98, 0.97, 0.91), smoothstep(0.58, 0.79, density));
		vec3 combined = rgb * alpha * (1.0-shadow) + vec3(0.19, 0.25, 0.31) * shadow;
		alpha = alpha * (1.0-shadow) + shadow;
		combined = combined * (1.0-cover) + light * cover;
		alpha = alpha * (1.0-cover) + cover;
		rgb = combined / max(0.00001, alpha);
	}
	COLOR = vec4(rgb, alpha);
}
