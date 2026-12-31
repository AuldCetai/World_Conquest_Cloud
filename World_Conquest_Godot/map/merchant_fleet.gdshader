shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform sampler2D available : filter_nearest, repeat_disable;
uniform float view_zoom = 1.;
uniform float clock_override = -1.;
varying vec2 patch_uv;
varying float wake;
varying float pennant;
varying float wave;
varying vec4 light;
varying float shadow;
varying float hull_beam;

vec4 lookup(int row, float position) {
	float index = clamp(position,0.,1.)*float(textureSize(tracks,0).x-1);
	int i = int(floor(index));
	vec4 a = texelFetch(tracks,ivec2(i,row),0);
	vec4 b = texelFetch(tracks,ivec2(min(i+1,textureSize(tracks,0).x-1),row),0);
	vec4 at = mix(a,b,fract(index));
	at.w = round(fract(index)>.5 ? b.w : a.w)+mix(a.w-round(a.w),b.w-round(b.w),fract(index));
	return at;
}

void vertex() {
	// All instances share the same ship mesh. UV rows select the wake,
	// hull, movable sail shadows, three independently trimmed sails and a streamer.
	float part = floor(UV.y*.5);
	vec2 uv = UV-vec2(0.,2.*part);
	int row = int(INSTANCE_CUSTOM.x);
	float seed = INSTANCE_CUSTOM.y;
	float style = mod(INSTANCE_CUSTOM.z,4.);
	hull_beam = part==1. ? (style==1. ? 32. : (style==3. ? 41. : 38.)) : 0.;
	pennant = step(7.5,part);
	float laps = INSTANCE_CUSTOM.w;
	float hour = (clock_override<0. ? TIME : clock_override)/3600.;
	float breeze = TAU*(231.*hour + seed);
	float drive = hour*laps + seed + .000092*laps*sin(breeze);
	float progress = fract(drive);
	vec4 origin = lookup(row,progress);
	float service = texelFetch(available,ivec2(row/2,1),0).r;
	float laden = step(.85,service);
	float show = step(INSTANCE_CUSTOM.z>=4. ? .85 : .5,service) *
		texelFetch(available,ivec2(int(round(origin.w)),0),0).r;
	// Discard unavailable voyages as degenerate geometry before computing
	// rigging and courses. All vertices on this ship share the same origin.
	if (show<.5 || origin.z<=.001 || (part>7.5 && view_zoom<=4.)) {
		VERTEX = vec2(0.);
		light = vec4(0.);
		patch_uv = uv;
		wake = 0.;
		wave = 0.;
		shadow = 0.;
	} else {
		float reef = clamp((origin.w-round(origin.w))*2.5,0.,1.);
		float small = 1.-smoothstep(.65,3.,view_zoom);
		float size = (.96 + .06*sin(seed*38.) + .12*small*(1.-reef)) * (style==3. ? 1.08 : (style==1. ? .94 : 1.));
		float swell = TAU*(688.*hour+seed);
		wave = TAU*(1372.*hour+seed);
		wake = step(part,.5);
		shadow = float(part>=2. && part<5.);
		float travel = progress - wake*(.42+uv.y*4.85)*laps/3600.;
		vec4 spot = origin;
		if (wake>.5) spot = lookup(row,travel);
		float reach = laps*.72/3600.;
		vec2 heading = lookup(row,travel+reach).xy - lookup(row,travel-reach).xy;
		heading /= max(length(heading),.0001);
		vec2 right = vec2(-heading.y,heading.x);
		vec2 center = spot.xy+.042*right*sin(swell);
		mat2 basis = mat2(right,-heading);
		float wind = -.36 + .30*sin(center.y*.004+center.x*.002)+.085*sin(breeze);
		vec2 air = vec2(cos(wind),sin(wind));
		float across = dot(air,right);
		float trim = .56*across+.025*sin(swell);
		float fullness = .87+.10*dot(heading,air)+.045*sin(breeze);
		float ink = .93+.062*cos(seed*35.);
		light = vec4(vec3(ink)*mix(vec3(1.),vec3(1.09,1.04,.91),laden),show*origin.z);
		patch_uv = uv;
		if (wake>.5) {
			VERTEX = center + right*((2.*uv.x-1.)*(1.64+2.6*uv.y))*size;
			// The course may just have emerged from fog. A visible bow must
			// not illuminate the part of its wake still in a hidden sea zone.
			light.a *= spot.z * step(0.,travel)*texelFetch(available,ivec2(int(round(spot.w)),0),0).r;
		} else if (pennant>.5) {
			// Its masthead streamer responds to the relative wind. Six strips
			// let the tapered cloth lift and fold around the binding.
			vec2 windward = normalize(air-.67*heading);
			vec2 crosswind = vec2(-windward.y,windward.x);
			float u = uv.y;
			float fold = sin(TAU*(hour*2560.+seed)-5.9*u)+.43*sin(TAU*(hour*3471.+seed)-10.8*u);
			float halfwidth = (.18-.082*u)*size;
			float eddy = .11*u*fold;
			float cast = (1.66+.23*sin(swell))*(1.-.44*reef)*size;
			vec2 mast = center - heading*((style==1. ? 2. : 6.)*.045*size);
			VERTEX = mast + windward*cast*u + crosswind*(eddy+(2.*uv.x-1.)*halfwidth);
			vec3 dye = style==3. ? vec3(1.,.75,.27) : (style==0. ? vec3(.13,.41,.42) : vec3(.83,.22,.115));
			light.rgb = mix(dye,vec3(1.,.69,.13),laden)*(.92+.19*fold);
			light.a *= smoothstep(4.,12.,view_zoom);
		} else {
			// Native design dimensions are 192 by 256. Bows face negative Y.
			vec2 local = (uv-vec2(.5))*vec2(192.,256.);
			if (part>1.5) {
				float mast = mod(part-2.,3.);
				float angle = trim;
				float yard = .97;
				float mount = 6.;
				if (mast==1.) {
					mount = -48.;
					angle += .14;
					yard = style==1. ? 0. : (style==0. ? .55 : .66);
				} else if (mast==2.) {
					mount = 58.;
					angle -= .12;
					yard = style==3. ? .48 : (style==2. ? .37 : 0.);
				} else if (style==1.) {
					mount = 2.;
					yard = 1.05;
				}
				local = vec2(local.x,(local.y-11.)*fullness)*yard*(1.-.295*reef);
				local = mat2(vec2(cos(angle),sin(angle)),vec2(-sin(angle),cos(angle)))*local;
				local.y += mount;
				local += shadow*vec2(5.,7.);
				local += (1.-shadow)*vec2(.8*sin(breeze),.7*cos(swell));
				light.rgb += .03*sin(swell + mast);
			}
			VERTEX = center + basis*local*(.045*size);
			UV = (uv + vec2(style,step(1.5,part))) * vec2(.25,.5);
		}
	}
}

void fragment() {
	if (pennant>.5) {
		float seam = abs(2.*patch_uv.x-1.);
		float margin = max(.07,fwidth(seam));
		float fork = 1.-smoothstep(.85+seam*.125,.92+seam*.125,patch_uv.y);
		float hem = smoothstep(.47,.80,seam);
		float band = 1.-smoothstep(.022,.079,abs(patch_uv.y-.17));
		vec3 dye = mix(light.rgb,vec3(1.,.86,.51),.33*hem+.62*band);
		COLOR = vec4(dye,light.a*fork*(1.-smoothstep(1.-margin,1.02,seam)));
	} else if (wake>.5) {
		float back = patch_uv.y;
		float beam = patch_uv.x*2.-1.;
		float swirl = sin(27.*back-wave+beam*5.);
		float chop = sin(64.*back-wave+.84*swirl+13.*beam);
		vec2 froth = texture(pattern,vec2(.31*beam+.018*swirl,1.67*back-wave/TAU)).rg-.5;
		float side = abs(beam+.045*swirl+.048*froth.g);
		float crest = abs(side-.76+.13*exp(-back*14.)+.026*chop);
		float fringe = max(fwidth(beam),.032);
		float edge = (1.-smoothstep(.008,.04+fringe,crest))*min(1.,.092/fringe);
		float foam = 1.-smoothstep(.02,.4+.14*back,side);
		float wash = 1.-smoothstep(.04,.89,side);
		float start = smoothstep(0.,.17,back);
		// Tiny vortices break the clean edge into rings and short foam
		// beads immediately aft. No scrolling screen-space texture.
		float ribbon = abs(side-.44-.077*swirl-.11*back+.052*chop+.14*froth.g);
		float curl = (1.-smoothstep(.024,.095+fringe,ribbon))*min(1.,.12/fringe);
		float beads = smoothstep(.12,.31,froth.r+.42*froth.g)*smoothstep(-.21,.66,swirl+.58*chop);
		float alpha = (.36+.18*chop+.14*beads)*edge + start*(.17+.083*swirl)*foam + (.062+.04*chop)*wash;
		alpha += (.094+.094*swirl)*curl + beads*wash*(.34+.23*foam);
		alpha *= (1.-smoothstep(.18,1.,back)) * smoothstep(0.,.07,back);
		COLOR = vec4(mix(vec3(.48,.88,.86),vec3(.99,1.,.92),edge+.35*foam),light.a*alpha);
	} else {
		vec4 mark = texture(TEXTURE,UV);
		float distant = 1.-smoothstep(.42,2.,view_zoom);
		if (hull_beam==0.) {
			mark.rgb = mix(mark.rgb,vec3(1.,.90,.64),.66*distant);
			mark.a = min(1.,mark.a*(1.+distant*.54));
		}
		if (hull_beam==0. && shadow<.5) {
			float silk = sin(26.*patch_uv.x + 5.*patch_uv.y-wave);
			mark.rgb *= 1.+.037*silk*smoothstep(3.,11.,view_zoom);
		}
		if (shadow>.5) mark = vec4(.048,.067,.074,.40*mark.a);
		if (hull_beam>0.) {
			// A pressure wave opens from the stem, follows the hull, then
			// breaks into a few white flecks beside the cargo deck.
			vec2 local = (patch_uv-.5)*vec2(192.,256.);
			float run = max(0.,local.y+102.);
			float flutter = sin(run*.19-wave+.036*local.x);
			float chop = sin(run*.44-wave*2.+1.9*flutter);
			float rail = hull_beam*sqrt(clamp(run/68.,0.,1.))+.046*run+2.6+1.6*flutter;
			float gap = abs(abs(local.x)-rail);
			float aa = max(fwidth(gap),1.);
			float side = 1.-smoothstep(.0,3.+aa,gap);
			float veil = (1.-smoothstep(.0,8.+aa,gap))*.19;
			float lift = smoothstep(.1,11.,run)*(1.-smoothstep(43.,161.,run));
			float crest = lift*(side*(.42+.18*flutter+.16*chop)+veil)*min(1.,4./aa);
			crest *= smoothstep(.0,6.,49.-abs(local.x));
			float alpha = mark.a+(1.-mark.a)*crest;
			mark = vec4(mix(vec3(.79,.98,.98),mark.rgb,mark.a/max(.0001,alpha)),alpha);
		}
		COLOR = mark * light;
	}
}
