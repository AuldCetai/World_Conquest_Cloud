shader_type canvas_item;
render_mode unshaded;
uniform sampler2D island_index : filter_nearest, repeat_disable;
uniform sampler2D island_pages : filter_linear, repeat_disable;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform sampler2D groves : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D ground : filter_linear_mipmap, repeat_enable;
uniform vec4 info;
uniform float camera_zoom = 1.;
uniform bool detailed = true;
varying vec2 world_point;

void vertex() {
	world_point = VERTEX;
}

#include "res://map/fast_ice.gdshaderinc"

// The mesh supplies the exact shoreline. A one-texel duplicate apron lets
// the filtered elevation and illumination cross atlas pages continuously.
vec4 sample_relief(vec2 p) {
	// Clamp the fractional part too. The four distant taps can cross
	// the atlas edge, where wrapping to another page creates thin bands.
	vec2 dims = vec2(textureSize(island_index,0));
	vec2 cell = clamp((p-info.xy)/info.z,vec2(0.),dims-vec2(.0001));
	ivec2 key = ivec2(cell);
	vec2 tile = round(texelFetch(island_index,key,0).rg*255.);
	if (tile == vec2(0.)) return vec4(1.,0.,.5,0.);
	vec2 uv = (info.w+2.)*tile + 1. + fract(cell)*info.w;
	return textureLod(island_pages,uv/vec2(textureSize(island_pages,0)),0.);
}

// Rims are cut into the same basalt as the shield. The asymmetry and
// winding gullies are anchored in world coordinates through every zoom.
float rim(vec2 p, vec2 axes, vec2 warp, float grain) {
	vec2 offset = p/axes;
	float r = length(offset + .38*warp + vec2(.17,-.12)*grain);
	float facing = dot(offset,vec2(.79,.61));
	float wall = 1.-smoothstep(.052,.37,abs(r-.91));
	float lip = 1.-smoothstep(.035,.22,abs(r-1.10));
	float pit = 1.-smoothstep(.46,.93,r);
	return wall*(.12+.55*facing) + lip*(.38-.19*facing+.36*grain) - pit*(.60+.30*grain);
}

// Blend radial erosion fields. Picking a single closest summit creates
// a straight watershed across the saddle between two volcanoes.
float influence(vec2 q) {
	float k = 320./(dot(q,q)+40.);
	return k*k*k;
}

uniform bool inhabited = false;
#include "res://map/australia.gdshaderinc"

vec4 relief(vec2 p, float lod) {
	vec4 field = sample_relief(p);
	bool surveyed = inhabited && p.y < 15771.;
	if (!surveyed && field.r >= .999) return vec4(0.);
	float depth = min(field.r*255.,128.)*.25-6.;
	// Preserve the fine coastline, averaging only hill relief at atlas scale.
	if (camera_zoom < .21) {
		vec2 step_x = vec2(.23,.097)/camera_zoom;
		vec2 step_y = vec2(-step_x.y,step_x.x);
		vec3 soft = sample_relief(p+step_x).gba + sample_relief(p-step_x).gba
				  + sample_relief(p+step_y).gba + sample_relief(p-step_y).gba;
		field.gba = mix(field.gba,soft*.25,.68*(1.-smoothstep(.038,.21,camera_zoom))*smoothstep(3.,16.,depth));
	}
	float close = detailed ? smoothstep(1.05,4.7,camera_zoom) : 0.;
	vec2 ll = vec2(128.5,45.8)+p*vec2(17.8/3000.,-16.1/2400.);
	vec2 mass = textureLod(pattern,p/166.,max(0.,lod+1.6)).rg-.5;
	vec2 cuts = textureLod(pattern,(p+3.4*mass)/39.,max(0.,lod+3.7)).rg-.5;
	vec2 grain = textureLod(pattern,(p+.75*cuts)/9.,max(0.,lod+5.8)).rg-.5;
	if (au_enabled && australian_land(ll)) {
		return vec4(australian_relief(p,ll,depth,lod,close,mass,cuts,grain),1.);
	}
	// The inland distance uses the upper 118 codes. Warp the middle of
	// the veil only, preserving exact opacity at both encoded limits.
	float inland = clamp((field.r*255.-137.)/118.,0.,1.);
	float veil = smoothstep(0.,1.,inland + inland*(1.-inland)*(.89*mass.y+.48*cuts.g+.21*grain.x));
	float latitude = abs(ll.y)+2.8*mass.y;
	float tropic = 1.-smoothstep(19.,34.,latitude);
	float polar = smoothstep(51.,69.,latitude);
	float tundra = smoothstep(45.,55.,latitude);
	float icecap = smoothstep(56.,65.,-ll.y);
	float austral = smoothstep(112.,116.,ll.x)*(1.-smoothstep(143.,151.,ll.x))
				   *smoothstep(10.,17.,-ll.y)*(1.-smoothstep(36.,41.,-ll.y));
	// Retain the original near-shore survey. Its distance field saturates
	// across the interior, so blend in a continuous, world-space upland field.
	if (surveyed && inland > 0.) {
		vec2 hills = textureLod(pattern,(p+mass*90.)/470.,max(0.,lod+.3)).rg-.5;
		float outback = austral*(1.-smoothstep(145.,149.,ll.x));
		float himalaya = (1.-smoothstep(92.,106.,ll.x))*(1.-smoothstep(3.,9.,abs(ll.y-31.+2.*hills.x)));
		float elevation = .31+.30*hills.x+.21*mass.x+.10*cuts.y+.44*himalaya-.12*outback;
		float canopy_density = .44+.21*tropic+.46*hills.g+.29*mass.r-.53*outback-.30*polar;
		float lightness = .5+.21*hills.g+.27*mass.g+.14*cuts.y;
		field.gba=mix(field.gba,clamp(vec3(elevation,lightness,canopy_density),vec3(0.),vec3(1.)),smoothstep(.01,.83,inland));
		veil=0.;
	}
	float h = field.g + .078*cuts.r + .036*grain.g;
	float shade = field.b-.5;
	float ridge = smoothstep(.37,.73,h+.34*abs(shade)+.07*mass.r);
	float wind = .55*mass.x + .33*cuts.y - .15*grain.r;
	// The western dry belt continues across the outer sand islands.
	// Keep the coarse forest mask from cutting a line through the scrub.
	float scrub = smoothstep(110.,112.,ll.x)*(1.-smoothstep(114.,117.,ll.x))
				   *smoothstep(16.,21.,-ll.y)*(1.-smoothstep(30.,36.,-ll.y));
	float canopy = mix(field.a,min(field.a,.49+.24*wind),scrub);
	float rain = canopy+.29*wind+.28*grain.g;
	float forest = smoothstep(.34,.80,rain)*(1.-.79*ridge);
	float alpine = smoothstep(.68,.89,h+.36*polar+.1*(1.-tropic)+.07*cuts.y);
	float snow = max(icecap, max(alpine*(1.-tropic*.95),polar*(.49+.44*wind)));
	vec3 meadow = mix(vec3(.41,.488,.232),vec3(.76,.663,.34),clamp(.53+wind,0.,1.));
	meadow = mix(meadow,vec3(.735,.455,.255)+.18*wind,austral*(1.-canopy));
	// Exposed maritime grass and low heath, then bare stone on the
	// coldest coasts. Preserve small patches of warmer sedge.
	vec3 heath = mix(vec3(.257,.343,.215),vec3(.598,.521,.312),smoothstep(-.23,.29,wind+.30*cuts.x));
	meadow = mix(meadow,heath,tundra);
	vec3 green = mix(vec3(.125,.263,.165),vec3(.354,.472,.198),clamp(.52+wind+.27*cuts.r,0.,1.));
	green = mix(green,vec3(.08,.286,.20)+.23*wind,.4*tropic);
	vec3 stone = mix(vec3(.285,.267,.219),vec3(.631,.589,.466),clamp(.53+cuts.r+.33*grain.g,0.,1.));
	float volcanic = 0.;
	// Mauna Loa, Mauna Kea, Kilauea and Haleakala.
	if (ll.x>202. && ll.x<206. && ll.y>18.6 && ll.y<21.4) {
		vec2 dp = vec2(3000./17.8,-2400./16.1);
		vec2 base = vec2(128.5,45.8);
		vec2 a = p-(vec2(204.39,19.475)-base)*dp;
		vec2 b = p-(vec2(204.42,19.82)-base)*dp;
		vec2 c = p-(vec2(204.71,19.42)-base)*dp;
		vec2 m = p-(vec2(203.75,20.71)-base)*dp;
		vec2 w = p-(vec2(204.13,19.69)-base)*dp;
		float wa = influence(a);
		float wb = influence(b);
		float wc = influence(c);
		float wm = influence(m);
		float ww = influence(w);
		float weight = wa+wb+wc+wm+ww;
		vec2 cone = (wa*a+wb*b+wc*c+wm*m+ww*w)/weight;
		float dominance = max(max(wa,wb),max(wc,max(wm,ww)))/weight;
		float radius = min(min(length(a),length(b)),min(length(w),min(length(c),length(m))));
		vec2 flow = (cone+2.1*cuts+.72*grain)/(radius+2.85);
		float lava = textureLod(pattern,.45*flow+.051*cuts+.006*cone,max(0.,lod+3.32)).r-.5;
		float ash = smoothstep(.26,.64,h+.19*mass.g)*(1.-smoothstep(44.,73.,radius));
		float taper = smoothstep(3.9,12.5,length(cone))*smoothstep(.46,.86,dominance);
		float chute = (1.-smoothstep(.008,.163,abs(lava+.17*grain.g)))*ash*taper;
		stone = mix(stone,vec3(.34,.265,.213)+.21*cuts.r+.13*lava*taper,ash*.73);
		stone *= 1.-.37*chute;
		ridge = max(ridge,.82*ash);
		// The shields have distinct summit forms, from broad collapsed
		// scarps to smaller overlapping cinder cones.
		volcanic = rim(vec2(a.x-.37*a.y,a.y+.16*a.x),vec2(3.85,6.4),cuts,grain.x)
				+ .79*rim(b,vec2(3.17,2.55),cuts,grain.x)
				+ .51*rim(b+vec2(-3.2,1.42),vec2(1.69,2.16),grain,cuts.y)
				+ .90*rim(c,vec2(4.2,3.6),cuts,grain.x)
				+ .40*rim(c+vec2(.52,-1.21),vec2(1.93,1.86),grain,cuts.y)
				+ .82*rim(vec2(m.x,m.y+.24*m.x),vec2(5.61,2.73),cuts,grain.x)
				+ .67*rim(w,vec2(1.84,2.42),cuts,grain.x);
	}
	float fold = 0.;
	float grit = 0.;
	if (close > 0.) {
		vec2 uv = (p+3.*mass+.44*cuts)/37.;
		vec4 soil = textureLod(ground,uv,max(0.,lod+4.8))-.5;
		if (forest > 0.) {
			// A second, oblique grove breaks up repeated canopy clusters.
			vec2 local = (p+2.6*mass+.25*cuts)/28.;
			vec2 crosswind = vec2(.93*local.x+1.16*local.y,.93*local.y-1.16*local.x);
			vec3 high = textureLod(groves,local,max(0.,lod+5.2)).rgb;
			vec3 low = textureLod(groves,crosswind,max(0.,lod+5.8)).rgb;
			vec3 bed = mix(high,low,smoothstep(-.21,.34,mass.x+.80*cuts.y));
			green = mix(green,bed,.47*close);
		}
		meadow *= 1.+(.16*soil.r+.17*soil.a)*close;
		vec2 stone_uv = (p+1.36*cuts+.26*grain)/vec2(8.7,6.1);
		vec2 cracks = textureLod(pattern,stone_uv,max(0.,lod+6.)).rg-.5;
		grit = close*(.32*soil.r+.14*soil.a+.28*cracks.x);
		float fissure = 1.-smoothstep(.004,.098,abs(.72*cracks.r+.23*grain.x+.16*cuts.y));
		stone *= 1.+close*(.39*cracks.g+.22*soil.r-.185*fissure);
		vec2 delta = vec2(.003,.004);
		vec2 slope = textureLod(pattern,uv+delta,max(0.,lod+3.8)).rg
				   - textureLod(pattern,uv-delta,max(0.,lod+3.8)).rg;
		fold = close*(dot(slope,vec2(.58,.42))*(.33+.67*ridge)+.16*soil.a);
	}
	vec3 terrain = mix(mix(meadow,green,forest),stone,ridge);
	vec3 frost = mix(vec3(.329,.449,.539),vec3(.94,.954,.931),clamp(.73+.65*shade+.38*wind+.13*grain.r,0.,1.));
	if (icecap > .02) {
		vec2 wall = vec2(.81*p.x+.58*p.y,.81*p.y-.58*p.x);
		vec2 ice = textureLod(pattern,wall/vec2(71.,128.)+.083*mass+.012*cuts,max(0.,lod+2.7)).rg-.5;
		float lead = 1.-smoothstep(.008,.052,abs(ice.r+.32*mass.g+.07*grain.r));
		frost = mix(frost,vec3(.24,.50,.61),.38*lead*smoothstep(-.23,.23,ice.g+.46*cuts.y));
		frost += .19*ice.g;
		snow *= 1.-.59*smoothstep(.64,.86,h+.35*abs(shade)+.13*wind);
	}
	terrain = mix(terrain,frost,snow);
	float low = smoothstep(.05,.46,camera_zoom);
	float light = (shade+volcanic)*mix(.64,1.04,low) + .21*cuts.r + .13*grain.r + fold;
	terrain *= clamp(1.+light*(1.-.58*snow),.48,1.68);
	// A narrow, broken strand at true scale. Bright coral sand gives way
	// to shingle on cold coasts and charcoal on the basalt headlands.
	float rock = smoothstep(.041,.276,abs(shade)+.63*mass.x+.33*cuts.g+.22*grain.y+.17*grit);
	vec3 sand = mix(vec3(.792,.734,.505),vec3(.90,.838,.616),tropic);
	sand = mix(sand,vec3(.445,.455,.424),tundra);
	vec3 coast = mix(sand,vec3(.293,.26,.218)+.27*cuts.r,rock);
	coast = mix(coast,vec3(.722,.862,.908)+.13*grain.r,icecap);
	float width = max(.29,1.43+.75*cuts.g+1.23*mass.g+.96*grain.y-.57*rock+.74*grit);
	float strand = 1.-smoothstep(-.22,width,depth+.34*grit);
	strand *= mix(.64,1.,smoothstep(.16,2.,camera_zoom));
	terrain = mix(terrain,coast+.17*grain.x+.31*grit,strand);
	// Feather the landfast ice inland. Its mottling and cracks are the
	// same expressions in the sea shader, down to the subpixel filter.
	if (ll.y < -65. && depth < 21.) {
		vec4 fast = landfast_ice(p,lod,1./max(.001,camera_zoom),-ll.y,1.);
		float inland = smoothstep(1.7,15.+4.*mass.r+3.*cuts.y,depth);
		terrain = mix(terrain,fast.rgb,fast.a*(1.-inland));
	}
	// Roll off the top of the snow's exposure without flattening
	// the grain or losing the pale blue fractures in sunlit ice.
	if (snow > .001) {
		vec3 excess = max(terrain-.89,vec3(0.));
		terrain -= smoothstep(.001,.12,snow)*excess*excess/(.108+excess);
	}
	return vec4(terrain,1.-veil);
}

void fragment() {
	COLOR = relief(world_point,log2(1./max(.001,camera_zoom)));
}
