shader_type canvas_item;
render_mode unshaded;

// This material is only assigned to the Korean relief tiles. Coast distance
// and elevation are in the same fixed map projection as towns and bridges.
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform sampler2D groves : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D cropland : source_color, repeat_enable, filter_linear_mipmap;
uniform float view_zoom = 1.;
uniform float camera_zoom = 1.;
uniform float preview_clock = -1.;
uniform bool wave_detail = true;
uniform bool detailed = true;
varying vec2 world_point;
#include "res://map/sea_motion.gdshaderinc"

void vertex() {
	world_point = VERTEX;
}

vec3 volcanic_lake(vec3 terrain, vec2 p, bool halla, float noise, float hours, float texel) {
	vec2 radius = halla ? vec2(.93,.64) : vec2(3.82,3.05);
	vec2 local = (p-(halla ? vec2(-331.24,1854.18) : vec2(-73.28,565.48)))/radius;
	float rim = length(local) + .046*sin(local.x*7.+local.y*4.) + .085*noise;
	rim += .04*sin(8.*local.y-4.*local.x)+.043*sin(14.*local.y+5.*local.x);
	float aa = max(.022,texel/radius.y*.65);
	float coast = smoothstep(.47,1.03,rim);
	vec3 water = mix(vec3(.066,.235,.311),vec3(.195,.542,.605),coast);
	vec2 ripple = textureLod(pattern,p/vec2(4.5,2.1)-vec2(202.,83.)*hours,1.3).rg-.5;
	float light = sin(1.9*p.x + 7.8*p.y + 4.*noise - TAU*hours*390.);
	float glint = smoothstep(.44,.94,light)*smoothstep(-.032,.22,ripple.g+.46*noise);
	water += vec3(.14,.20,.205)*(glint+.35*ripple.r)*smoothstep(2.,6.,camera_zoom);
	vec3 ledge = mix(vec3(.24,.23,.195),vec3(.744,.715,.594),clamp(.53+noise-.34*local.x,0.,1.));
	vec3 crater = mix(water,ledge,smoothstep(.88-aa,.88+aa,rim));
	return mix(crater,terrain,smoothstep(.96-aa,1.26+aa,rim));
}

void fragment() {
	vec2 p = world_point;
	vec4 field = texture(TEXTURE,UV);
	float d = (field.r-.5)*22.;
	float aa = clamp(fwidth(d)*.58,.034,1.12);
	float hours = (preview_clock<0. ? TIME : preview_clock)/3600.;
	float near = detailed ? smoothstep(2.2,9.,view_zoom) : 0.;
	float pixel = 1./max(camera_zoom,.01);
	vec2 weathering = texture(pattern,p/158.).rg-.5;
	vec2 mottles = texture(pattern,(p+2.9*weathering)/34.).rg-.5;
	vec2 silt = texture(pattern,p/6.7).rg-.5;
	float grain = .47*weathering.r+.36*mottles.g+.17*silt.g;
	// Relax only the painted strand, within a fraction of a map unit.
	// Bilinear taps from the broader distance field round headlands and
	// inlets. Taper these taps before a tile edge so the halo stays exact.
	float edge = d;
	if (near>0. && abs(d)<4.) {
		vec2 gap = min(UV,vec2(1.)-UV)*vec2(textureSize(TEXTURE,0));
		float span = smoothstep(1.,8.,min(gap.x,gap.y));
		float broad = (textureLod(TEXTURE,UV,2.55).r-.5)*22.;
		float bend = clamp(.83*(broad-d),-.36,.36)*span;
		float beach = .39*mottles.x+.20*silt.r+.23*weathering.g;
		edge += near*(bend+beach)*(1.-smoothstep(.85,4.,abs(d)));
	}
	float opacity = 1.0;
	vec3 tint = vec3(0.);
	vec3 bay = vec3(0.);
	if (edge < aa+.35) {
		// Golden tidal flats in the Yellow Sea, blue in the eastern bays.
		float depth = max(.0,-edge);
		float shelf = depth*(1.-.33*mottles.r+.13*weathering.g);
		float west = 1.-smoothstep(-425.,-165.,p.x);
		float shallows = 1.-smoothstep(1.3,6.7,shelf);
		bay = mix(vec3(.085,.317,.428),vec3(.114,.51,.51),shallows);
		bay = mix(bay,vec3(.60,.760,.607),1.-smoothstep(.04,1.64,shelf));
		bay = mix(bay,vec3(.579,.577,.367),.46*west*shallows*smoothstep(-.17,.23,grain));
		bay += .052*mottles.g + .051*weathering.r + .018*silt.r;
		if (near>.0 && wave_detail) {
			vec4 white = shore_break(depth,p,vec4(.0,.56,.0,1.),hours);
			bay = mix(bay,white.rgb,white.a);
		}
		opacity = (1.-smoothstep(1.35,9.3,shelf))*(1.-smoothstep(9.4,10.6,depth));
	}
	if (edge >= -aa-.35) {
		float altitude = field.g*field.g;
		float face = field.b-.5;
		float snow_cap = smoothstep(.51,.73,altitude+.154*mottles.g+.12*grain-.078*face);
		float woodland = smoothstep(.18,.75,field.a*2. + .53*weathering.g+.43*mottles.r+.16*silt.r);
		float open_ground = 1.-smoothstep(.045,.15,altitude);
		float low = smoothstep(-.21,.19,grain-.31*weathering.g);
		vec3 soil = mix(vec3(.394,.488,.237),vec3(.694,.628,.346),low);
		vec3 evergreen = mix(vec3(.145,.28,.198),vec3(.308,.434,.196),.48+.85*weathering.g+.38*mottles.g);
		if (near>0.) {
			// Small, broken terraces and mossy tree beds. A separate set of
			// surveyed fields and live trees sits on top of this underpainting.
			vec3 paddies = texture(cropland,(p+1.4*weathering+.18*mottles)/39.).rgb;
			vec3 canopy = texture(groves,(p+2.1*weathering+.22*mottles)/31.).rgb;
			soil = mix(soil,paddies,.29*near*open_ground);
			evergreen = mix(evergreen,canopy,.37*near);
		}
		tint = mix(soil,evergreen,woodland*(1.-.63*snow_cap));
		float stone = smoothstep(.28,.65,altitude+.64*abs(face)+.14*mottles.r+.07*grain);
		vec3 basalt = mix(vec3(.263,.236,.205),vec3(.64,.602,.496),clamp(.48+.70*mottles.r+.41*grain,0.,1.));
		tint = mix(tint,basalt,stone*.92);
		vec3 ice = mix(vec3(.50,.596,.643),vec3(.976,.971,.906),clamp(.74+.92*face+.22*silt.g,0.,1.));
		tint = mix(tint,ice,snow_cap*(1.-.3*abs(face)));
		tint *= clamp(1.0 + face*(1.15-.42*snow_cap)+.23*grain+.079*mottles.g+.10*silt.r,.48,1.54);
		if (near>.0 && stone>.02) {
			// Wind-scoured snow and exposed layers of rock on the ridges.
			vec2 gravel = textureLod(pattern,(p + .36*silt)/vec2(3.2,1.95),1.6).rg-.5;
			float bed = .54*gravel.x+.41*silt.y-.13*mottles.x;
			float cracks = 1.-smoothstep(.026,.078,abs(bed));
			float frost = .15*gravel.r+.21*gravel.g+.17*bed-.082*cracks;
			tint *= 1.0+near*stone*frost;
		}
		// Relief shadow is baked from the measured gradient, including
		// the volcanic rim. Only the lake colour and surface move.
		bool halla = p.y>1800.;
		vec2 center = halla ? vec2(-331.24,1854.18) : vec2(-73.28,565.48);
		if (distance(p,center)<9.) {
			tint = volcanic_lake(tint,p,halla,silt.g,hours,pixel);
		}
		float cliff = smoothstep(.035,.31,abs(face)+.18*weathering.x+.15*mottles.y);
		vec3 shore = mix(vec3(.857,.788,.536),vec3(.405,.414,.333),cliff);
		shore += .10*silt.r+.075*mottles.x;
		float strand = .58+.25*mottles.g+.23*weathering.g-.22*cliff;
		tint = mix(shore,tint,smoothstep(.018,strand,edge));
	}
	// The northern margin is a continuous extension of the surveyed hills.
	// Past the two border rivers these ridges disappear in cold mountain mist.
	if (field.a>.494) {
		float distance_north = max(0.,(field.a-.495)*230.);
		float veil = smoothstep(.0,78.,distance_north);
		vec2 drift = textureLod(pattern,(p+8.*weathering)/143.-vec2(hours*1.0,0.),2.3).rg-.5;
		float cloud = smoothstep(3.,92.,distance_north+veil*(35.*drift.y+24.*weathering.x));
		vec3 cold = mix(vec3(.346,.476,.548),vec3(.823,.866,.861),.36+.84*drift.r+.66*grain+.25*field.b);
		tint = mix(tint,cold,cloud*.94);
		opacity *= 1.-smoothstep(57.,105.,distance_north+15.*drift.x+6.*grain);
	}
	COLOR = vec4(mix(bay,tint,smoothstep(-aa,aa,edge)),opacity);
}
