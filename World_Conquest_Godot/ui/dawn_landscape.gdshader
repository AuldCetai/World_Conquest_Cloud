shader_type canvas_item;
render_mode unshaded;

// Coordinates of the dawn painting, independent of window size and cropping.
const vec2 FRAME = vec2(1672.,941.);
uniform float phase;
uniform float current_phase;
uniform sampler2D breeze : filter_linear, repeat_enable;

float oval(vec2 p, vec2 at, vec2 radius) {
	vec2 q = (p-at)/radius;
	return 1. - smoothstep(.49,1.,dot(q,q));
}

float billow(vec2 pos) {
	return texture(breeze,pos).r;
}

// Offset neighboring streamlines in opposite directions, tapering slowly
// downstream. The slope stays shallow so highlights do not fold on themselves.
float deflect(vec2 p, vec2 rock, vec2 extent) {
	vec2 d = p-rock;
	vec2 q = d/extent;
	return -.54*d.y*exp(-dot(q,q));
}

// The branch pivots are in the dark interior of the canopy. Only the ends
// take the full gust. The trunk, mountain ridge and roof lines stay fixed.
vec2 wind_at(vec2 p, float t) {
	float wind = t*2. - p.x*.0046;
	float gust = sin(wind) + .43*sin(2.*wind + 1.5);
	vec2 sway = vec2(0.);
	if (p.y < 296. && p.x < 1110.) {
		float needle = sin(.045*p.x+.021*p.y-9.*t);
		float tips = oval(p,vec2(936.,105.),vec2(172.,120.));
		float lower = oval(p,vec2(570.,207.),vec2(137.,75.));
		float flex = tips+lower*.72;
		float arm = smoothstep(318.,1000.,p.x)*(1.-smoothstep(195.,271.,p.y))*(1.-smoothstep(1080.,1110.,p.x));
		sway = vec2(1.12*gust+.4*needle, 1.48*gust+.43*sin(5.*t-.04*p.x))*flex;
		sway += vec2(1.75*gust, 2.4*sin(wind-.81)+1.2*sin(4.*t-.005*p.x))*arm;
	} else if (p.y>300. && p.y<630.) {
		float leaves = oval(p,vec2(1567.,470.),vec2(167.,87.))
			+ .64*oval(p,vec2(1462.,489.),vec2(62.,60.))
			+ .48*oval(p,vec2(998.,577.),vec2(63.,39.))
			+ oval(p,vec2(413.,471.),vec2(146.,156.));
		sway += leaves*vec2(1.1*gust+.45*sin(6.*t-.058*p.y), .59*sin(wind-.045*p.x));
	} else if (p.y>640.) {
		float fern = oval(p,vec2(174.,766.),vec2(196.,122.));
		float blades = oval(p,vec2(1127.,854.),vec2(106.,70.))
			+ oval(p,vec2(980.,800.),vec2(67.,43.))
			+ oval(p,vec2(890.,728.),vec2(109.,57.))
			+ oval(p,vec2(786.,700.),vec2(96.,45.));
		float comb = sin(6.*t - p.x*.041 + p.y*.019);
		sway += blades*vec2(3.75*gust+.95*comb,1.44*gust+.53*comb);
		sway += fern*vec2(2.5*gust,1.45*sin(3.*t+p.x*.027));
	}
	return sway;
}


// Reconstruct just the short reach behind the original painted ferry using
// clear stretches of water from either side. Preserve the distant bank line.
vec3 river_paint(sampler2D paper, vec2 p) {
	vec3 base = texture(paper,p/FRAME).rgb;
	if (p.x<1345. || p.x>1612. || p.y<665. || p.y>828.) return base;
	float bank = 690.+.044*(p.x-1440.);
	float depth = p.y-bank;
	float rower = oval(p,vec2(1520.,697.),vec2(51.,32.));
	float roof = smoothstep(1382.,1405.,p.x)*(1.-smoothstep(1537.,1550.,p.x))*smoothstep(-6.,-1.,depth);
	float hull = smoothstep(1346.,1377.,p.x)*(1.-smoothstep(1586.,1611.,p.x))*smoothstep(7.,30.,depth);
	float cover = max(rower,max(roof,hull))*(1.-smoothstep(807.,827.,p.y));
	vec2 bank_uv = vec2(1448.+.91*(p.x-1515.),688.7+depth);
	vec2 left_uv = vec2(1300.+(p.x-1350.)*.29, 682.5+depth+.012*(p.x-1350.));
	vec2 right_uv = vec2(1588.+.31*(p.x-1350.),696.7+depth+.017*(p.x-1350.));
	float w = smoothstep(1338.,1495.,p.x);
	vec3 clear = mix(texture(paper,left_uv/FRAME).rgb,texture(paper,right_uv/FRAME).rgb,w);
	// The hat and staff are above the waterline in the original.
	vec3 land = texture(paper,bank_uv/FRAME).rgb;
	clear = mix(land,clear,smoothstep(-3.,.4,depth));
	return mix(base,clear,cover);
}

void fragment() {
	vec2 p = UV*FRAME;
	float t = phase*TAU;
	vec2 sample_at = p - wind_at(p,t);
	// The two original silhouettes are now articulated cranes. A small
	// feathered swatch of sky from the same cloud band fills their old perch.
	if (p.x>1145. && p.x<1250. && p.y>147. && p.y<221.) {
		float ink = max(oval(p,vec2(1175.,192.),vec2(24.,18.)),
			oval(p,vec2(1217.,172.),vec2(29.,21.)));
		vec3 sky = texture(TEXTURE,(p+vec2(-49.,-6.))/FRAME).rgb;
		COLOR = vec4(mix(texture(TEXTURE,UV).rgb,sky,ink),1.);
	} else {
		COLOR = vec4(river_paint(TEXTURE,sample_at),1.);
	}

	// Warm cloud breaks and low banks of valley mist. Each sampled noise
	// coordinate travels an integer number of seamless tiles in one period.
	if (p.x>387. && p.x<1310. && p.y<579.) {
		float high = oval(p,vec2(950.,239.),vec2(356.,148.));
		float light = oval(p,vec2(783.,253.),vec2(234.,175.));
		float ridge = oval(p,vec2(855.,371.),vec2(313.,87.));
		float floor_fog = oval(p,vec2(646.,468.),vec2(248.,94.));
		float h = p.y+.15*p.x;
		float cloud = billow(vec2(p.x*.0022-phase, h*.008));
		float mist = billow(vec2(.0038*p.x-phase, h*.018+cloud*.45));
		float light_break = .52+.25*sin(2.*t-.9)+.23*sin(3.*t+.9);
		vec3 amber = vec3(1.,.61,.27);
		float sun = light*(.78+.22*sin(t));
		float angle = (p.x-762.) / max(p.y-196.,60.);
		float beam = billow(vec2(angle*.29+.08*sin(t),.1));
		float shaft = smoothstep(.48,.85,beam)*smoothstep(276.,338.,p.y)*oval(p,vec2(821.,382.),vec2(218.,124.));
		COLOR.rgb += amber*(sun*.09*light_break + .11*shaft*(.4+light_break) + high*.12*(cloud-.45));
		float vapor = smoothstep(.25,.87,mist*.71+cloud*.29);
		COLOR.rgb = mix(COLOR.rgb, vec3(1.,.883,.674), (.23*floor_fog+.18*ridge)*vapor);
	}

	if (p.y>647. && p.x>645.) {
		// Differentiate water, bank and rocks. Reflection wavelets
		// spread and lengthen towards the viewer. Leave masonry undisturbed.
		float bank = 650.+.047*(p.x-650.);
		float shore = smoothstep(bank,bank+10.,p.y)*smoothstep(650.,684.,p.x);
		float rushes = smoothstep(0.,24.,p.x-(735.+(p.y-650.)*1.73));
		float water = shore*rushes;
		water *= 1.-oval(p,vec2(1045.,740.),vec2(83.,20.));
		water *= 1.-oval(p,vec2(1151.,790.),vec2(121.,32.));
		water *= 1.-oval(p,vec2(1448.,875.),vec2(142.,38.));
		water *= 1.-oval(p,vec2(1610.,832.),vec2(57.,17.));
		water *= 1.-oval(p,vec2(1022.,815.),vec2(64.,23.));
		water *= 1.-oval(p,vec2(775.,696.),vec2(101.,40.));
		water *= 1.-oval(p,vec2(914.,720.),vec2(92.,49.));
		water *= 1.-oval(p,vec2(1146.,872.),vec2(105.,88.));
		if (water>.001) {
			float front = clamp((p.y-652.)/286.,0.,1.);
			// Project streamlines into perspective. The lower part of the
			// reach moves faster. Split the current at each outcrop.
			vec2 coords = vec2(2.1*log(1.+(p.x-645.)/800.),p.y-bank);
			coords.y += deflect(p,vec2(1050.,740.),vec2(93.,37.))
				+deflect(p,vec2(1157.,790.),vec2(122.,51.))
				+deflect(p,vec2(1450.,875.),vec2(150.,58.))
				+deflect(p,vec2(1610.,832.),vec2(73.,29.));
			coords.y = log(1.+max(0.,coords.y)*.007)*3.3;
			// Transport both the waves and their light to the right; these
			// layers pass a whole number of noise tiles during a cycle.
			vec2 current = coords - vec2(current_phase,0.);
			float broad = billow(current*vec2(2.,.84));
			float lace = billow(vec2(3.*coords.x-4.*current_phase,coords.y*1.85+.22*broad));
			float crest = sin(29.*coords.y-2.*TAU*current.x+4.4*broad+2.6*lace);
			float strength = water*(.56 + .68*front);
			vec2 ripple = vec2(7.1*(broad-.5),2.65*(lace-.5)+.54*crest)*strength;
			vec3 flow = river_paint(TEXTURE,sample_at+ripple);
			float gold = oval(p,vec2(1175.,784.),vec2(197.,200.));
			float flash = smoothstep(.49,.98,crest)*smoothstep(.48,.81,lace);
			flow += (.09+.145*gold)*vec3(1.,.77,.44)*(broad+lace-1.);
			flow += flash*vec3(1.,.85,.54)*(.18+.21*gold);
			float streak = smoothstep(.65,.94,lace*.76+broad*.24);
			// A broken filament travels with the water rather than pulsing in place.
			float track = coords.y*5.7+.23*broad+.056*sin(6.*TAU*current.x);
			float flecks = billow(vec2(3.*current.x,floor(track)*.28));
			float thread = 1.-smoothstep(.013,.065,abs(fract(track)-.5));
			float glint = thread*smoothstep(.47,.80,flecks)*(.5+.5*lace);
			flow = mix(flow,vec3(1.,.902,.69),min(.79,streak*(.32+.34*front)+.63*glint));
			COLOR.rgb = mix(COLOR.rgb,flow,water);
		}
	}
}
