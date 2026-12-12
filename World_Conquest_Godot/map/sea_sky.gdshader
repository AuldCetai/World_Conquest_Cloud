shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform vec2 world_size;
uniform float view_zoom = 1.0;
uniform bool natural_shoreline = false;

// Filter each bright band around its original sine maximum. Match its
// integrated brightness even when the peak is narrower than one pixel.
float glint_band(float phase, float width, float footprint) {
	float d = abs(fract(phase + .25) - .5);
	float span = max(width,footprint);
	return clamp(min(.5 + (width-d)/span,2.0*width/span),0.0,1.0);
}

// The low-frequency field moves with the wind, independent of the camera.
// Integer-period velocities meet again at Godot's hourly TIME rollover.
float vapour(vec2 p, float hour) {
	vec2 advected = p / 1500.0 - vec2(hour, 0.0);
	vec2 curl = texture(pattern, advected * 2.0 + vec2(0.35, 0.16)).rg - 0.5;
	float bulk = texture(pattern, advected + 0.063 * curl).r;
	float billows = texture(pattern, p / 345.0 - vec2(4.0, 1.0) * hour + 0.09 * curl).g;
	return 0.73 * bulk + 0.27 * billows;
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
		// Wind blows in the same easterly direction as the cloud field.
		// The two channels share each filtered noise lookup. Break long
		// crests into short glints, with finer ripples only at close zoom.
		vec2 wind = vec2(0.97 * p.y - 0.24 * p.x, 0.97 * p.x + 0.24 * p.y);
		vec2 shoals = texture(pattern, p / 148.0 - vec2(4.0, 1.0) * hour).rg;
		vec2 swell = texture(pattern, wind / vec2(86.0, 34.0) - vec2(1.0, 21.0) * hour).rg;
		float turns = wind.y * 0.26 + shoals.g * 1.18 + swell.r * 0.23 - 267.0 * hour;
		float swell_span = fwidth(turns);
		float fine = 1.0 - smoothstep(0.16, 0.46, swell_span);
		float crest = glint_band(turns, .093, swell_span);
		float glint = crest * smoothstep(0.43, 0.79, swell.g) * fine;
		float ripple = wind.y * 0.62 + wind.x * 0.16 + shoals.r * 1.7 - 477.0 * hour;
		float ripple_span = fwidth(ripple);
		float close_view = 1.0 - smoothstep(0.15, 0.39, ripple_span);
		float flecks = glint_band(ripple, .075, ripple_span) * close_view;
		glint += 0.24 * flecks * smoothstep(0.51, 0.79, swell.r);
		alpha = sea * (0.014 + 0.032 * swell.g + 0.105 * glint + shore * (0.045 + 0.11 * glint));
	}
	if (cloud_lod > 0.001) {
		float density = vapour(p, hour);
		float cloud = smoothstep(0.60, 0.84, density) * cloud_lod;
		float shadow = smoothstep(0.61, 0.85, vapour(p - vec2(12., 9.), hour)) * 0.10 * cloud_lod;
		float cover = cloud * 0.31;
		vec3 light = mix(vec3(0.74, 0.80, 0.81), vec3(0.98, 0.97, 0.91), smoothstep(0.58, 0.79, density));
		vec3 combined = rgb * alpha * (1.0-shadow) + vec3(0.19, 0.25, 0.31) * shadow;
		alpha = alpha * (1.0-shadow) + shadow;
		combined = combined * (1.0-cover) + light * cover;
		alpha = alpha * (1.0-cover) + cover;
		rgb = combined / max(0.00001, alpha);
	}
	COLOR = vec4(rgb, alpha);
}
