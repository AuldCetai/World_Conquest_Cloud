// Filter each bright band around its original sine maximum. Match its
// integrated brightness even when the peak is narrower than one pixel.
float glint_band(float phase, float width, float footprint) {
	float d = abs(fract(phase + .25) - .5);
	float span = max(width,footprint);
	return clamp(min(.5 + (width-d)/span,2.0*width/span),0.0,1.0);
}

// Japan now has one weather pass over both water and land, at every zoom.
uniform bool ambient_clouds = true;
uniform bool wave_motion = true;
// The low-frequency field moves with the wind, independent of the camera.
// Integer-period velocities meet again at Godot's hourly TIME rollover.
float vapour(vec2 p, float hour) {
	vec2 advected = p / 1500.0 - vec2(hour, 0.0);
	vec2 curl = texture(pattern, advected * 2.0 + vec2(0.35, 0.16)).rg - 0.5;
	float bulk = texture(pattern, advected + 0.063 * curl).r;
	float billows = texture(pattern, p / 345.0 - vec2(4.0, 1.0) * hour + 0.09 * curl).g;
	return 0.73 * bulk + 0.27 * billows;
}

// The old background remains visible through the translucent light and
// shadow strokes. Two crossing swells travel at different speeds, shorter
// wavelets follow the wind. Velocities wrap at the end of the clock hour.
vec4 wave_paint(vec2 p, float hour) {
	vec2 w = vec2(.844*p.x + .536*p.y, -.536*p.x + .844*p.y);
	vec2 drift = texture(pattern, p / 121.0 - vec2(6., 3.)*hour).rg - .5;
	vec2 sea = texture(pattern,w / vec2(22.,44.) - vec2(69.,-6.)*hour).rg - .5;
	vec2 wind = texture(pattern,vec2(w.x-.3*w.y,w.y) / vec2(7.5,26.) - vec2(134.,-9.)*hour).rg - .5;
	float roller = .213*w.x + 1.76*drift.r + .53*sea.r - 404.*hour;
	float cap = .40*w.x - .152*w.y + 1.45*drift.g + .55*sea.g + .26*wind.r - 582.*hour;
	float width = max(fwidth(roller),.006);
	float cap_width = max(fwidth(cap),.01);
	float sharpness = 1.-smoothstep(.07,.20,width);
	float chop = 1.-smoothstep(.09,.24,cap_width);
	float body = .5+.5*cos(TAU*(roller-.19));
	float swell = smoothstep(-.075,.23, .62*sea.g + .38*drift.g + .35*wind.r);
	float foam = glint_band(roller,.028,width) * swell * sharpness;
	float spark = glint_band(cap,.026,cap_width)*smoothstep(.06,.285,wind.g+.48*sea.r)*chop;
	// Glancing sun on a few small facets, broken up by capillary ripples.
	float rim = glint_band(roller+.079,.013,width)*smoothstep(.06,.29,wind.g+.18*sea.g)*sharpness;
	float tiny = glint_band(cap*2.+wind.r*.75,.032,2.*cap_width)*smoothstep(.14,.37,wind.g+wind.r*.55)*chop;
	// A second crossing pattern catches the low sun in broken, wind-
	// driven patches. Reuse the three existing samples; never attach
	// highlights to screen coordinates, even outside the original chart.
	float crosswind = .145*w.x+.58*w.y+1.23*sea.r+.9*wind.g-291.*hour;
	float facets = glint_band(crosswind,.063,max(fwidth(crosswind),.035));
	float gust = smoothstep(-.085,.30,drift.r-.5*drift.g+.41*sea.g);
	float fleck = facets * gust * smoothstep(.04,.26,wind.r+.52*sea.g) * chop;
	float gold = (.197+.74*tiny+.46*spark+.29*rim)*fleck;
	float sun = clamp(.30*foam + .32*spark + .205*rim + .33*tiny + gold,0.,.82);
	float trough = (1.-body)*(.075+.040*swell)*sharpness;
	float blue = (.022+.072*body+.065*sea.g+.06*drift.g)*sharpness;
	vec3 shade = vec3(.034,.180,.257);
	vec3 jade = vec3(.468,.837,.817);
	vec3 flash = mix(vec3(.78,.952,.93),vec3(1.,.93,.72),smoothstep(.035,.38,spark+tiny+4.*gold));
	float a = trough+max(.0,blue)+sun;
	return vec4((shade*trough+jade*max(0.,blue)+flash*sun)/max(.0001,a),a);
}

// UV.x is signed shore distance in map units. White caps run towards
// shore and dissipate over static rocks without moving the actual coast.
vec4 shore_break(float depth, vec2 p, vec4 profile, float hour) {
	if (!wave_motion) return vec4(0.);
	float active_foam = (1.-smoothstep(.015,.39,profile.b)) * smoothstep(3.5,9.,view_zoom);
	float reach = max(.01,profile.g*8.);
	float fade = smoothstep(.16,.36,depth)*(1.-smoothstep(reach*.49,reach*.94,depth));
	vec2 surge = texture(pattern,p/52.0-vec2(13.,6.)*hour).rg - .5;
	vec2 lace = texture(pattern,p/5.5-vec2(41.,24.)*hour).rg - .5;
	float t = depth*.575 + .89*surge.r + .13*lace.g + 704.*hour;
	float width = max(fwidth(t),.012);
	float front = glint_band(t,.044,width);
	float froth = glint_band(t-.10,.095,width);
	float pull = glint_band(t-.237,.016,width);
	float spray = smoothstep(-.14,.20,lace.r+.32*surge.g);
	float breaking = smoothstep(-.19,.13,surge.g+.38*lace.g);
	float strength = .26+.74*breaking;
	float shine = strength*(front*(.34+.42*spray) + .36*froth*spray+.25*pull*spray);
	float backwash = .10 + .14*smoothstep(-.07,.23,surge.r+.32*lace.r);
	vec3 pigment = mix(vec3(.46,.79,.72),vec3(.945,.965,.866),smoothstep(.03,.46,shine));
	return vec4(pigment,active_foam*fade*min(.80,backwash+shine));
}

// Use camera scale on both sides of the chart boundary. The earlier
// terrain transition at close range must not control wind or cloud cover.
vec4 sea_and_sky(vec2 p, float hour, float camera_scale, float sea, float shore, bool painted_waves) {
	float cloud_lod = 1.0 - smoothstep(0.80, 1.85, camera_scale);
	vec3 rgb = vec3(0.64, 0.83, 0.82);
	float alpha = 0.0;
	if (!wave_motion) {
		// Hold the average cool tint while skipping all time-varying detail.
		rgb = mix(rgb,vec3(.266,.594,.615),smoothstep(2.5,6.,camera_scale));
		alpha = sea * mix(.033,.115,smoothstep(2.5,6.,camera_scale));
	} else if (sea > 0.001) {
		float painterly = painted_waves ? smoothstep(2.5,6.0,camera_scale) : 0.;
		if (painterly < 1.) {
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
		if (painterly > 0.) {
			vec4 paint = wave_paint(p,hour);
			// Interpolate in premultiplied space to avoid a dip in brightness.
			float opacity = mix(alpha,paint.a*sea,painterly);
			rgb = mix(rgb*alpha,paint.rgb*paint.a*sea,painterly) / max(.0001,opacity);
			alpha = opacity;
		}
	}
	if (ambient_clouds && cloud_lod > 0.001) {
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
	return vec4(rgb, alpha);
}
