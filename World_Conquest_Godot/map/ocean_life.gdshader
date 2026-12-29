shader_type canvas_item;
render_mode unshaded;

// A complete pass is one instanced draw per visible species. Poses are
// functions of map time and anchor, never camera position or campaign RNG.
uniform int family;
uniform float zoom;
uniform float preview_clock = -1.;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
varying vec4 pulse;
varying vec2 loop;
varying vec2 southeast;
varying vec2 displacement;
varying float opacity;

mat2 bearing(vec2 f) {
	return mat2(f, vec2(-f.y, f.x));
}

void vertex() {
	float t = fract((preview_clock < 0. ? TIME : preview_clock) / 3600.);
	float key = round(INSTANCE_CUSTOM.r * 255.);
	float seed = key / 255.;
	float n = floor(UV.y*.5);
	UV.y -= n*2.;
	float active_member = step(n+.5,round(INSTANCE_CUSTOM.g*10.));
	float band = round(INSTANCE_CUSTOM.b * 2.);
	float high = INSTANCE_CUSTOM.a;
	float start = band < .5 ? .23 : (band < 1.5 ? .88 : 2.55);
	float ph = seed * TAU;
	float noise = fract(seed*31.49 + n*.618);
	float rate = fract(seed*17.23);
	float size = 1.12 + 2.1 / (1. + .45*zoom*zoom);
	float fade = smoothstep(start, start*2.,zoom);
	vec2 local = UV-.5;

	vec2 dir = vec2(1.,0.);
	vec2 point = vec2(0.);
	vec2 quad = vec2(1.);
	loop = vec2(0.);
	pulse = vec4(0.);
	displacement = vec2(0.);
	if (family <= 1) {
		// A parallel orbit for each animal. Scaling an offset from the
		// leader's tangent would reverse the calf on tight turns at low zoom.
		float side = n < 1.5 ? 1. : -1.;
		float partner = step(.5,n);
		float laps = 34.+floor(11.*rate);
		float q = TAU*fract(t*laps+seed) - (.2+.06*n)*partner;
		vec2 span = vec2(17.+3.6*rate,10.+4.8*fract(seed*31.49)) - vec2(4.9,4.15)*side*partner;
		vec2 heading = vec2(cos(q),sin(q));
		vec2 tangent = span*heading;
		float arc_speed = length(tangent);
		vec2 f = tangent/arc_speed;
		float sway = sin(TAU*fract(t*279.)+n*1.65+ph);
		point = span*vec2(heading.y,-heading.x);
		dir = normalize(f + vec2(-f.y,f.x)*(.047*sway));
		float growth = family == 0 ? mix(1.,.61,partner) : (.82-.095*n);
		float meter = size*growth;
		quad = vec2(10.,7.)*meter;
		// Local inverse radius for the wake and speed past the blowhole.
		displacement.x = min(.21,span.x*span.y*meter/(arc_speed*arc_speed*arc_speed));
		displacement.y = min(1.47,TAU*laps*arc_speed/(3600.*meter));
		float cycle = fract(t*(194.+floor(rate*11.)+n*4.) + .69*seed-.16*n);
		float breath = smoothstep(.02,.18,cycle)*(1.-smoothstep(.59,.83,cycle));
		float dive = smoothstep(.58,.68,cycle)*(1.-smoothstep(.70,.82,cycle));
		float stroke = TAU*fract(t*(1073.+103.*n)+noise);
		pulse = vec4(cycle,breath,dive,stroke);
		loop = vec2(fract(347.*t+seed),fract(59.*t+noise));
		fade *= .87+.10*smoothstep(.6,5.,zoom);
	} else if (family == 2) {
		// A staggered school skims above the surface, then re-enters.
		float travel = fract(t*(495.+floor(rate*129.))+seed-n*.032+.018*noise);
		float leap = fract(2.*travel-.173*noise);
		float lift = max(0.,sin(PI*clamp((leap-.12)/.52,0.,1.)));
		float x = (travel-.5)*27. + 2.8*(noise-.5);
		float w = x*.18+ph;
		float eddy = 2.8*w+ph+.44*n;
		point = vec2(x,2.*sin(w)+5.7*(fract(n*.3797+rate)-.5)+.42*sin(eddy));
		dir = normalize(vec2(1.,.36*cos(w)+.21168*cos(eddy)));
		quad = vec2(3.2,2.) * (.77+.26*noise) * min(size,1.76);
		pulse = vec4(leap,lift,noise,TAU*fract(t*6289.+noise));
		fade *= .82*smoothstep(.0,.15,travel)*(1.-smoothstep(.81,1.,travel));
	} else {
		// Petrels bank on the southern wind. Terns fly in shorter beats.
		float crossings = 201.+floor(rate*81.);
		float drift = fract(t*crossings+seed);
		float slide = (drift-.5)*82.-(2.59+.42*noise)*n+.6*sin(ph+2.*n);
		float arc = slide*.058 + ph;
		float strokes = mix(6160.,2984.,high)+floor(noise*352.);
		float stroke = TAU*fract(t*strokes+noise);
		float roll = TAU*fract(t*171.+noise);
		float bank = sin(roll);
		float flap = smoothstep(-.23,.57,sin(TAU*fract(t*615.+noise)))*(.97-.44*high);
		float flank = mod(n,2.) < 1. ? -1. : 1.;
		point = vec2(slide,4.6*sin(arc)+flank*n*(1.71+.28*noise)+.68*bank);
		// Track the derivative of both the flock arc and the individual
		// bird's roll. Wings stay perpendicular to actual travel.
		dir = normalize(vec2(1.,.2668*cos(arc)+(.68*TAU*171./(82.*crossings))*cos(roll)));
		quad = vec2(2.4,3.8)*size*(1.+.25*high)*(.89+.2*noise);
		pulse = vec4(stroke,bank,flap,high);
		fade *= .81*smoothstep(0.,.11,drift)*(1.-smoothstep(.88,1.,drift));
	}
	// Transform a fixed world light into the local basis of each animal.
	// Shadows stay southeast through a turn, just as on the Japan sheet.
	float angle = key*2.399963;
	vec2 facing = bearing(vec2(cos(angle),sin(angle))) * dir;
	southeast = vec2(.52,.85) * bearing(facing);
	opacity = fade*COLOR.a;
	VERTEX = active_member * (point + bearing(dir)*(local*quad));
}

float thread(float d,float w) {
	return 1.-smoothstep(0.,w+min(.19,fwidth(d))*.62,abs(d));
}

vec3 coat(vec2 p) {
	float dive = pulse.z;
	float tail = 1.-smoothstep(-2.03,-.35,p.x);
	p.x -= tail*(.13+.14*sin(pulse.w+p.x*.72)+.32*dive);
	p.y += tail*.096*cos(pulse.w-.84*p.x);
	float fin = smoothstep(.54,1.09,abs(p.y))*(1.-smoothstep(.73,1.48,abs(p.x)));
	p.x += fin*.16*sin(pulse.w+sign(p.y)*.45);
	p.y *= 1.+fin*.13*cos(pulse.w);
	return vec3(p/vec2(10.,7.)+.5,tail);
}

vec4 breach(vec2 position, float tail, vec4 paint, float shadow) {
	float lift = pulse.y;
	float dive = pulse.z;
	vec2 salt = texture(pattern,position*.22-loop).rg-.5;
	float wet = clamp(lift+.37*dive*tail-.61*dive*smoothstep(-1.,1.,position.x),0.,1.);
	vec3 skin = mix(vec3(.048,.205,.28),paint.rgb,wet*.98);
	skin += vec3(.12,.15,.13)*wet*smoothstep(.09,.36,salt.g);
	float a = paint.a*(.072+.916*wet);
	float shade = .22*shadow*lift*(1.-a);
	vec3 rgb = skin*a+vec3(.035,.12,.17)*shade;
	a += shade;
	float aft = 2.23-position.x;
	// On a turn the wake stays behind along the arc the body just swam.
	float bend = max(-position.x,0.);
	float arc = .5*bend*bend*displacement.x;
	float wake = abs(position.y - arc/(1.+arc))-.23-.34*sqrt(max(aft,0.))-.061*aft+.2*salt.y;
	float bow = thread(wake,.082)+.51*thread(wake-.23,.059);
	bow *= smoothstep(-.24,.65,aft)*(1.-smoothstep(1.,6.75,aft))*lift;
	float age = (pulse.x-.202)*18.;
	float lag = displacement.y*age;
	vec2 vent = position-vec2(1.12-lag,min(.62,.5*lag*lag*displacement.x));
	float radial = length(vent)+.16*salt.x;
	float ring = thread(radial-.12-.62*age,.065)+.48*thread(radial-.04-.48*age,.05);
	ring *= smoothstep(-.04,.36,age)*(1.-smoothstep(.7,2.4,age));
	vec2 jet = vent + vec2(-.42,.51)*age+.26*salt;
	float spray = 1.-smoothstep(.0,.15+max(.0,age)*.69,length(jet)*(.92+.36*salt.g));
	spray *= smoothstep(.0,.27,age)*(1.-smoothstep(.49,1.68,age));
	float white = clamp((bow+.56*ring)*(.43+.83*salt.r)+spray*1.24,0.,1.);
	rgb = mix(rgb,vec3(.895,.99,.96),white);
	a = mix(a,1.,white);
	return vec4(rgb/max(.00001,a),a);
}

vec4 shoal(vec2 p) {
	float lift = pulse.y;
	vec2 fall = vec2(-.078,0.)*lift + .27*southeast*lift;
	vec2 q = p+fall;
	float mask = 1.-smoothstep(.49,.7,length(p*vec2(.94,3.6)));
	float tail = 1.-smoothstep(-.58,-.13,q.x);
	q.y -= .103*sin(pulse.w+4.*q.x)*tail;
	float body = length((q-vec2(.04,0.))*vec2(1.,5.3));
	float back = 1.-smoothstep(.41,.59,body);
	float fork = (1.-smoothstep(.04,.11,abs(abs(q.y)+.65*(q.x+.39))))*smoothstep(-.73,-.60,q.x)*tail;
	float wing = length(vec2(q.x+.61*abs(q.y)-.09,abs(q.y)-.22*lift)*vec2(1.6,.89));
	float fin = (1.-smoothstep(.19,.31,wing))*lift;
	float glint = thread(q.y+.031,.066)*back;
	float age = pulse.x-.63;
	float rip = thread(length(p+vec2(age*2.,0.))-.02-.99*age,.048);
	rip *= smoothstep(-.04,.13,age)*(1.-smoothstep(.16,.36,age));
	float launch = pulse.x-.105;
	float fleck = thread(length(p+vec2(.34+launch*2.7,0.))-.02-.81*launch,.039);
	rip += .54*fleck*smoothstep(-.03,.042,launch)*(1.-smoothstep(.08,.26,launch));
	vec3 fish = mix(vec3(.069,.47,.54),vec3(.85,.96,.91),.54*lift+.52*glint);
	float splash = clamp(.81*rip+(.20+.5*lift)*fork+.48*fin,0.,1.);
	float a = max(splash,back*(.19+.78*lift));
	float eye = 1.-smoothstep(.012,.065,length(q-vec2(.41,-.042)));
	vec3 rgb = mix(fish,vec3(.81,.985,.92),splash);
	rgb *= 1.-.81*eye;
	float shade = (.076+.21*lift)*mask*(1.-a);
	return vec4((rgb*a+vec3(.03,.16,.22)*shade)/max(.001,a+shade),a+shade);
}

vec2 feather(vec2 p) {
	float arm = smoothstep(.06,.89,abs(p.y));
	float wave = sin(pulse.x-.9*arm);
	p.x += pulse.z*arm*(.18-.14*wave)+.11*pulse.y*p.y;
	p.y *= 1.+pulse.z*arm*(.56*wave*wave+.15)-.12*sign(p.y)*pulse.y;
	return vec2(p.x,p.y*.5)+.5;
}

void fragment() {
	vec2 local = UV-.5;
	vec4 ink;
	if (family <= 1) {
		vec2 body = local*vec2(10.,7.);
		vec3 uv = coat(body);
		vec4 paint = texture(TEXTURE,uv.xy);
		float shadow = texture(TEXTURE,uv.xy-.24*southeast/vec2(10.,7.)).a;
		ink = breach(body,uv.z,paint,shadow);
	} else if (family == 2) {
		ink = shoal(local*vec2(3.2,2.));
	} else {
		vec2 xy = local*vec2(2.4,3.8);
		vec2 wing_uv = feather(xy);
		vec4 bird = texture(TEXTURE,wing_uv);
		bird.a *= 1.-smoothstep(.48,.50,max(abs(wing_uv.x-.5),abs(wing_uv.y-.5)));
		vec2 shade_uv = feather(xy-.54*southeast);
		float edge = max(abs(shade_uv.x-.5),abs(shade_uv.y-.5));
		float shade = textureLod(TEXTURE,shade_uv,3.5).a*.235*(1.-bird.a)*(1.-smoothstep(.46,.5,edge));
		// At an extreme bank the soft end of a shadow can touch the
		// canvas rim. Fade only its penumbra, leaving the wing tips intact.
		shade *= 1.-smoothstep(.455,.49,max(abs(local.x),abs(local.y)));
		vec3 back = bird.rgb*mix(vec3(1.),vec3(.46,.51,.56),pulse.w*smoothstep(.05,.4,abs(xy.y)));
		ink = vec4((back*bird.a+vec3(.03,.11,.14)*shade)/max(.001,bird.a+shade),bird.a+shade);
	}
	COLOR = vec4(ink.rgb,ink.a*opacity);
}
