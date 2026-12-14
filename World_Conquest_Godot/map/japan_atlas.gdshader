shader_type canvas_item;
render_mode unshaded;

// A2. Geographic inputs use the exact camera coordinates. Only the pigment
// sampling varies across a patch, so roads and waterways stay registered.
uniform sampler2D paints : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D summit : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D height_map : filter_linear_mipmap, repeat_disable;
uniform sampler2D land_coverage : filter_linear_mipmap, repeat_disable;
uniform sampler2D biome_mask : filter_linear_mipmap, repeat_disable;
uniform sampler2D land_noise : filter_linear_mipmap, repeat_enable;
uniform vec2 world_size;
uniform vec3 groves[9];
uniform float zoom;
varying vec2 world;
varying float strength;

void vertex() {
	world = VERTEX;
	strength = COLOR.a;
}

vec2 seed_at(vec2 cell) {
	vec3 v = fract(cell.xyx * vec3(.1031,.1030,.0973));
	v += dot(v,v.yzx + 33.33);
	return fract((v.xx+v.yz)*v.zy);
}

// Each square fades into the next inside a narrow overlap. Explicit world
// mip levels keep patch boundaries and single tree crowns stable on zoom.
vec3 swatch(vec2 p, vec2 tile, float span, float rotation) {
	vec2 cell = p / span;
	vec2 f = fract(cell);
	vec2 blend = smoothstep(vec2(.391),vec2(.609),f);
	float level = clamp(log2(213.0/(span*zoom)),0.,4.);
	vec3 rgb = vec3(0.);
	for(int k=0;k<4;k++){
		vec2 side = vec2(float(k%2),float(k/2));
		vec2 factor = mix(1.-blend,blend,side);
		float w = factor.x*factor.y;
		if (w > .0001) {
			vec2 jitter = seed_at(floor(cell)+side+tile*31.)-.5;
			float a = jitter.x * rotation;
			vec2 offset = mat2(vec2(cos(a),sin(a)),vec2(-sin(a),cos(a))) * (f-side);
			vec2 u = clamp(.5 + offset*.48+jitter*.166,vec2(.047),vec2(.953));
			vec2 pigment = (tile+u)*.5;
			vec3 ink = textureLod(paints,pigment,level).rgb;
			vec3 under = textureLod(paints,pigment,level+1.5).rgb;
			rgb += (ink+.47*(ink-under))*w;
		}
	}
	return rgb;
}

float blossom(vec2 p, float breakup){
	// All groves have the same monotone falloff and local breakup, so
	// only the nearest normalized distance needs to be shaded.
	float nearest = 2.;
	for (int i=0;i<9;i++){
		vec2 v = p-groves[i].xy;
		v.y = (v.y+.34*v.x)/.71;
		float dist = dot(v,v)/(groves[i].z*groves[i].z);
		nearest = min(nearest,dist);
	}
	return 1.-smoothstep(.055,.97,nearest+breakup*.36);
}

// The crater is 32.6% down the brush. Keep its axis registered to the
// surveyed Fuji summit, including as the close mountain tiles take over.
vec3 fuji(vec3 terrain, vec2 p, vec2 jitter, float detail) {
	vec2 uv = (p-vec2(1724.,1555.91))/vec2(79.,62.)+vec2(.5,.326);
	vec2 disk = uv-.5;
	float r2 = dot(disk,disk);
	if (r2>.246 || detail>=1.) return terrain;
	float level = max(0.,log2(512./(79.*zoom))-.25);
	vec3 cone = textureLod(summit,uv,level).rgb;
	float fade = smoothstep(.073,.234,r2+jitter.y*.017);
	return mix(terrain,cone,(1.-fade)*(1.-detail));
}

void fragment() {
	vec2 uv = world/world_size;
	float cover = texture(land_coverage,uv,-.18).r;
	float vicinity = textureLod(land_coverage,uv,2.).r;
	cover = mix(cover,1.,smoothstep(.8,.96,vicinity)*smoothstep(.05,.4,cover));
	float land = smoothstep(.19,.81,cover);
	vec3 result = vec3(0.);
	if (land>.001) {
		vec2 fleck = texture(land_noise,world/35.).rg-.5;
		vec2 local = texture(land_noise,world/193.).rg-.5;
		vec2 broad = texture(land_noise,world/706.).rg-.5;
		vec2 district = textureLod(biome_mask,uv,1.63).rg;
		vec2 here = uv + (local*1.7+fleck*.55)/world_size;
		vec2 sun = vec2(2.4,3.2)/world_size;
		float h = textureLod(height_map,here,.52).r;
		float average = textureLod(height_map,uv,2.4).r;
		float shade = textureLod(height_map,here+sun,1.32).r - textureLod(height_map,here-sun,1.32).r;
		float fold = clamp(4.5*shade+1.6*(h-average),-.64,.69);
		float near = smoothstep(2.1,5.9,zoom);
		float rise = mix(h,average,.52)+.025*local.x+.011*fleck.y;
		float grain = .036*fleck.x+.048*local.y+.036*broad.x;
		float farm = 1.-smoothstep(.006,.042,rise+.048*abs(fold)+grain*.5+district.r*.048-district.g*.08);
		float wood = smoothstep(.035,.081,rise+.06*district.r-.089*district.g+grain*.66);
		float alpine = smoothstep(.174,.333,rise+grain*.51+.018*abs(fold));
		float sakura = near<1. ? blossom(world,fleck.x) : 0.;
		vec2 warped = world + 6.*broad+2.35*local+.32*fleck;
		// Avoid sampling up to four pairs of pigment mips per unused
		// swatch. Retain the pine sample for pink groves outside forests.
		vec3 pine = vec3(0.);
		if(wood>0. || sakura>.001){
			pine = swatch(warped,vec2(0.),91.,1.13);
			pine = pine*vec3(.93,.88,.86)+vec3(.043,.047,.069);
		}
		float trees = clamp(wood+.7*(.282-pine.g)*wood*(1.-wood),0.,1.);
		float canopy = trees*(1.-.77*near);
		result = pine;
		if(canopy<1.){
			vec3 valley = swatch(warped,vec2(1.,1.),91.,1.24);
			valley = valley*vec3(.865,.84,.795)+vec3(.063,.075,.075);
			if(farm>.001 && near<1.){
				vec3 paddies = swatch(world+2.*broad,vec2(1.,0.),43.,1.6);
				valley = mix(valley,paddies*vec3(.80,.83,.88)+vec3(.085,.074,.059),farm*(1.-near)*(.63+.37*smoothstep(.03,.46,district.g)));
			}
			result = mix(valley,pine,canopy);
		}
		if(alpine>.001){
			vec3 stone = swatch(warped,vec2(0.,1.),130.,.83);
			stone = stone*vec3(.88,.90,.93)+vec3(.032,.031,.024);
			result = mix(result,stone,alpine*.94);
		}
		result *= 1.+fold*.25;
		result += max(fold,0.)*vec3(.123,.096,.043);
		result += max(-fold,0.)*vec3(.015,.056,.09);
		float snow = smoothstep(.54,.765,h+fleck.y*.054+.11*(1.-smoothstep(520.,970.,world.y)));
		result = mix(result,vec3(.86,.855,.804)+fold*.23,snow*.47);
		result = fuji(result,world,fleck,near);
		if(sakura>.001){
			float flower = smoothstep(.18,.40,pine.g+fleck.y*.11);
			vec3 pink = mix(vec3(.48,.254,.241),vec3(.94,.768,.692),flower);
			float bloom = smoothstep(.05,.46,fleck.x+.4*fleck.y+.28*flower);
			result = mix(result,pink,sakura*(.08+.85*bloom)*(1.-near));
		}
		float bank = (1.-smoothstep(.50,.78,vicinity)) * (1.-near);
		result = mix(result,vec3(.744,.67,.491),bank*.75);
	}
	COLOR = vec4(result,strength*land);
}
