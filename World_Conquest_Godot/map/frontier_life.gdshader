shader_type canvas_item;
render_mode unshaded;

// Each batch carries a plate number, local phase, signed travel (measured in
// quad widths), and opacity. Centres are already surveyed in map space.
mat2 bearing(vec2 axis) {
	return mat2(axis, vec2(-axis.y,axis.x));
}

void vertex() {
	float stamp = INSTANCE_CUSTOM.x;
	float seed = INSTANCE_CUSTOM.y;
	float reach = INSTANCE_CUSTOM.z;
	float phase = seed * TAU;
	float t = TIME * (TAU/3600.);
	float alpha = INSTANCE_CUSTOM.a;
	vec3 ink = vec3(1.);
	if (stamp >= 12. && stamp < 15.) {
		float wind = .023*sin(t*521.+phase)+.01*sin(t*853.+phase*2.);
		VERTEX.x += wind * (.92-UV.y*.69);
	} else if (stamp == 15.) {
		// Local powder and sand trails appear in brief gusts with clear gaps.
		float age = fract(t * (211./TAU) + seed);
		VERTEX.y *= .29;
		VERTEX.xy += vec2(abs(reach)*(2.*age-1.),.048*sin(564.*t+phase));
		ink = reach<0. ? vec3(.90,.97,1.) : vec3(.97,.78,.49);
		alpha *= .31 * smoothstep(.02,.28,age) * (1.-smoothstep(.38,.72,age));
	} else if (stamp >= 16. && stamp < 24.) {
		// Tangent-facing animals share an orbit with a little stride and head sway.
		float clock = t*(stamp==22. ? 159. : 97.)+phase;
		float gait = sin(t*2407.+phase);
		vec2 dir = normalize(vec2(-sin(clock),.51*cos(clock)));
		vec2 trail = vec2(cos(clock),.51*sin(clock))*reach;
		VERTEX.y += gait*(.013+.018*UV.x);
		VERTEX = trail+bearing(dir)*VERTEX;
		ink *= .81+.19*fract(seed*3.86);
	} else if (stamp >= 24. && stamp < 28.) {
		// Follow the local current. Entry and exit are inside the checked reach.
		float age = fract(t*(139./TAU)+seed);
		VERTEX.xy += vec2((2.*age-1.)*reach,.012*sin(776.*t+phase));
		alpha *= smoothstep(.0,.13,age)*(1.-smoothstep(.81,1.,age));
	} else if (stamp == 28. || stamp == 29.) {
		float path = t*248.+phase;
		vec2 dir = normalize(vec2(-sin(path),.68*cos(path)));
		float beat = .5+.5*cos(t*2706.+phase*7.);
		VERTEX.y *= .93 - .58*beat*smoothstep(-.4,.4,cos(path*3.));
		VERTEX = vec2(cos(path),.68*sin(path))*reach + bearing(dir)*VERTEX;
	} else if (stamp == 30.) {
		float age = fract(t*(710./TAU)+seed);
		VERTEX *= .27+.75*age;
		VERTEX.xy += vec2(.42*age+.055*age*sin(t*802.+phase),-.69*age);
		alpha *= .42*sin(PI*age);
	} else if (stamp == 31.) {
		VERTEX *= .85+.13*sin(t*3744.+phase)+.1*cos(t*7003.+phase);
	}
	UV = (vec2(mod(stamp,8.),floor(stamp/8.)) + UV*.97+.015)/vec2(8.,4.);
	COLOR *= vec4(ink,alpha);
}
