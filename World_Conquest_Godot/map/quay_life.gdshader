shader_type canvas_item;
render_mode unshaded;
uniform float preview_clock = -1.;
varying float part;
varying float opacity;
varying float phase;
varying float carrying;

void vertex() {
	part = floor(UV.y*.5);
	UV.y -= 2.*part;
	float seed = INSTANCE_CUSTOM.r;
	float tier = INSTANCE_CUSTOM.g;
	float rate = INSTANCE_CUSTOM.b;
	float h = (preview_clock<0. ? TIME : preview_clock)/3600.;
	opacity = COLOR.a;
	phase = TAU*fract(h*(846.+rate*3.)+seed);
	carrying = 0.;
	if (part < .5) {
		// In the local coordinates of the mooring, ahead of the first bow.
		float size = .71+.05*tier;
		float y = 1.58+.07*tier+.84*size;
		VERTEX = vec2(.65+.048*size,y) + (UV-vec2(.5,.015))*vec2(1.48,1.04)*size;
	} else if (part < 1.5) {
		float beat = TAU*fract(h*(312.+rate*4.-10.*tier)+seed);
		float stepper = sin(TAU*fract(h*(4120.+rate*13.)+seed));
		float outwards = smoothstep(-.986,.986,-cos(beat));
		float end = 1.76+.24*tier-(tier>=10. ? .76 : .27);
		// Pause to load before returning with a bundle from the head of the pier.
		carrying = 1.-smoothstep(-.23,.23,sin(beat));
		vec2 local = (UV-.5)*vec2(.43,.58);
		float turn = PI*carrying;
		local = mat2(vec2(cos(turn),sin(turn)),vec2(-sin(turn),cos(turn)))*local;
		VERTEX = vec2(.021*stepper, mix(-.31,end,outwards)) + local;
	} else {
		// Most birds are high and sparse. A few dip toward busy docks.
		float flight = TAU*fract(h*(191.+rate*4.)+seed);
		float turn = seed>.46 ? 1. : -1.;
		float loop = turn*flight;
		float flap = sin(TAU*fract(h*(4830.+rate*36.)+seed));
		float bank = smoothstep(-.26,.66,sin(flight*3.+seed));
		vec2 path = vec2((3.3+seed*2.7)*cos(loop)+.85*sin(loop*2.),
			3.9+2.55*sin(loop)+.47*sin(loop*2.));
		vec2 dir = turn*normalize(vec2(-(3.3+seed*2.7)*sin(loop)+1.70*cos(loop*2.),
			2.55*cos(loop)+.94*cos(loop*2.)));
		vec2 wing = VERTEX*vec2(.86,1.72);
		wing.y *= 1.-.33*flap*flap*bank-.12*turn*sign(wing.y);
		wing.x -= abs(wing.y)*(.08+.18*bank*flap);
		if (part<2.5) path += vec2(.42,.82);
		VERTEX = path + mat2(dir,vec2(-dir.y,dir.x))*wing;
		float appear = sin(TAU*fract(h*(52.+rate)+seed*3.));
		opacity *= smoothstep(-.13,.37,appear+.082*tier);
	}
}

void fragment() {
	vec2 p = UV*2.-1.;
	if (part < .5) {
		float d = length(vec2(p.x*.72,UV.y+.036));
		float edge = 2.45*d-phase/TAU+.038*sin(6.*p.x+phase);
		float crest = abs(fract(edge)-.5);
		float aa = max(fwidth(edge),.046);
		float thin = (1.-smoothstep(.0,.07+aa,crest))*min(1.,.125/aa);
		float froth = smoothstep(-.75,.93,sin(7.*p.x+phase+3.*d));
		float rim = smoothstep(.015,.16,UV.y)*(1.-smoothstep(.23,.71,d));
		COLOR = vec4(.73,.97,.935, (.24+.48*froth)*thin*rim*opacity);
	} else if (part < 1.5) {
		// Straw hat and indigo coat, with a bound bale on the return trip.
		p.y *= 1.35;
		float width = max(fwidth(p.x),.07);
		float shoulder = length((p+vec2(.0,.08))*vec2(.72,1.));
		vec2 sleeves = vec2(abs(p.x)-.51,p.y-.15);
		shoulder = min(shoulder,length(sleeves)+.31);
		float coat = 1.-smoothstep(.54,.54+width,shoulder);
		float cap = length(p+vec2(.08,.14));
		float lid = 1.-smoothstep(.35,.38+width,cap);
		vec3 hat = mix(vec3(.67,.35,.15),vec3(1.,.85,.49),1.-smoothstep(.23,.43,cap));
		vec2 box = abs(p-vec2(.0,.67));
		float bundle = (1.-smoothstep(.36,.36+width,max(box.x,box.y)))*carrying;
		vec3 cargo = mix(vec3(.65,.21,.08),vec3(1.,.78,.42),1.-smoothstep(.0,.14+width,min(box.x,box.y)));
		vec3 ink = mix(mix(vec3(.12,.24,.31),cargo,bundle),hat,lid);
		COLOR = vec4(ink,max(max(coat,lid),bundle)*opacity);
	} else {
		vec4 plume = texture(TEXTURE,UV);
		if (part<2.5) plume = vec4(.048,.125,.163,plume.a*.30);
		COLOR = vec4(plume.rgb,plume.a*opacity);
	}
}
