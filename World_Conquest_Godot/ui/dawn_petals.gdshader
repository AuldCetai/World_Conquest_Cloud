shader_type canvas_item;
render_mode unshaded, blend_mix;

uniform float phase;
varying vec4 tint;
varying float side;
varying float softness;

// Four independent seed channels supply release time, source, eddy and depth.
// One, two or three complete passages in 24 s, with a quiet interval in between.
void vertex() {
	vec4 s = INSTANCE_CUSTOM;
	float z = s.w*s.w;
	// A handful travel together in a stronger gust, fanning apart as they fall.
	bool stream = (INSTANCE_ID % 8) == 1;
	float turns = stream ? 2. : 1.0 + step(.36,s.w) + step(.87,s.w);
	float age = fract(phase*turns + (stream ? .23 + s.x*.105 : s.x));
	float t = TAU*phase;
	float a = TAU*s.z;
	float b = TAU*s.y;
	float u = smoothstep(0.,1.,age);
	float travel = mix(age,u,.25);
	float heading = t*2. + a*.35;
	float gust = sin(heading) + .43*sin(2.*heading + 1.5);
	float flutter = 8.*t + 3.*a + 14.*age;
	float seed = fract(s.z*13.8 + s.y*11.01);
	vec2 start;
	if (s.y < .44) {
		start = vec2(-70.,-80.+s.y*1680.);
	} else if (s.y < .76) {
		start = vec2(200.+(s.y-.44)*2480.,-50.);
	} else {
		// Blossom blowing into view from under the near boughs.
		start = vec2(65.+(s.y-.76)*1500.,25.+s.z*183.);
	}
	vec2 center = start + vec2(1500.+535.*seed, 570.+530.*s.z)*travel;
	float swirl = 1. + z*1.35;
	float drift = 2.*t - center.x*.0046;
	center.x += 47.*gust + swirl*(19.*sin(drift + a) + 10.*sin(4.*t+b));
	center.y += swirl*(22.*sin(drift+.4) + 18.*cos(3.*t+a) + 5.*sin(flutter)) - 27.*gust;
	if (stream) {
		float eddy = TAU*age + .53*sin(3.*t);
		center = vec2(-50.+1870.*travel,170.+495.*age+103.*sin(eddy-.45));
		center += vec2(66.*cos(eddy*2.+b),75.*sin(eddy*2.+a))*(.48+age);
		center += vec2(34.*sin(3.*t+b),12.*sin(flutter)) + 74.*(s.zy-.5);
	}

	// Project each petal from its own rolling, pitching tangent plane. The
	// shorter axis becomes almost edge-on, catching light on alternate faces.
	float roll = a + t*(5. + floor(seed*6.)) + 1.2*sin(3.*t+b);
	float yaw = b + .61*sin(flutter*.5) + .26*gust + t*(1.+floor(s.z*3.));
	float pitch = .52*sin(3.*t+b+.45*gust);
	float face = cos(roll)*cos(pitch);
	float span = 5.8 + 13.2*z + 14.*smoothstep(.88,1.,s.w);
	span *= .79 + .45*seed;
	vec2 p = VERTEX * span;
	p.y *= .77;
	vec2 axis = vec2(p.x*cos(pitch)+p.y*sin(roll)*sin(pitch), p.y*(.17+.83*abs(cos(roll))));
	VERTEX = center + mat2(vec2(cos(yaw),sin(yaw)),vec2(-sin(yaw),cos(yaw))) * axis;
	float fade = smoothstep(.02,.16,age)*(1.-smoothstep(.8,1.,age));
	float lit = .45 + .25*face + .16*sin(roll+.6) + .06*gust;
	vec3 rose = mix(vec3(.86,.29,.405),vec3(1.,.57,.625),seed);
	tint = vec4(mix(rose,vec3(1.,.92,.81),lit), fade*(.53+.45*s.w)*(.82+.18*abs(face)));
	side = sin(roll);
	softness = .035 + .19*smoothstep(.945,1.,s.w);
}

void fragment() {
	vec2 p = UV*2.-1.;
	p.y -= .105*(1.-p.x*p.x)*side;
	// Narrow foot, flared crown and a small notch between the two lobes.
	float notch = .21*max(0.,1.-abs(p.y)*3.9)*smoothstep(.36,.88,p.x);
	float edge = length(vec2(p.x+notch,p.y*(1.17-.38*p.x))) - .87;
	float feather = max(softness, .59*fwidth(edge));
	float fold = .5+.5*side*clamp(p.y*3.,-1.,1.);
	vec3 color = mix(tint.rgb,vec3(1.,.91,.86),.27*fold+.16*p.x+.11);
	color -= vec3(.022,.11,.08)*smoothstep(.09,.78,-p.x);
	COLOR = vec4(color, tint.a*(1.-smoothstep(-feather,feather,edge)));
}
