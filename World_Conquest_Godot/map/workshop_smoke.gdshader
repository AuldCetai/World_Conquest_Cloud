shader_type canvas_item;
render_mode unshaded;

// A short ribbon, seen from above. Its texture stays attached to the roof
// across camera moves. Differing phases keep adjacent fires independent.
varying float seed;
varying float strength;

void vertex() {
	seed = COLOR.r;
	strength = COLOR.a;
}

void fragment() {
	float t = TIME / 3600.0;
	float x = UV.x;
	float y = UV.y * 2.0 - 1.0;
	vec2 wind = vec2(x * .74 - t * 610.0, y * .21 + seed);
	float eddy = texture(TEXTURE, wind * .53 + seed).g;
	float wisps = texture(TEXTURE, wind + vec2(.37, t * 39.0)).r;
	float drift = x * (.16 * sin(7.0*x - 6.2831853 * (t * 477.0 + seed)) + .66 * (eddy - .5));
	float radius = .11 + x * .49;
	float center = (y - drift) / radius;
	float density = exp(-2.3 * center * center) * smoothstep(0.0, .085, x) * (1.0 - smoothstep(.16, .97, x));
	float cloud = smoothstep(.13, .80, wisps * .52 + eddy * .48);
	vec3 soot = mix(vec3(.33,.31,.285), vec3(.87,.86,.81), smoothstep(.02,.4,x) + .08 * (cloud-.5));
	COLOR = vec4(soot, strength * density * (.14 + .26 * cloud));
}
