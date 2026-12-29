shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform sampler2D sheet : source_color, repeat_disable, filter_linear_mipmap;
uniform sampler2D groves : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D cropland : source_color, repeat_enable, filter_linear_mipmap;
uniform vec2 sheet_size;
uniform float view_zoom = 1.;
uniform float camera_zoom = 1.;
uniform float preview_clock = -1.;
uniform bool wave_detail = true;
uniform bool relief_tile = false;
uniform bool detailed = true;
varying vec2 world_point;
#include "res://map/sea_motion.gdshaderinc"

#include "res://map/ocean_climate.gdshaderinc"

void vertex() {
	world_point = VERTEX;
}

vec3 island(vec2 p, vec4 field, vec2 mottle, float d, float close) {
	float elevation = field.g * field.g;
	vec2 silt = texture(pattern,p/3.2).rg - .5;
	float shade = field.b - .5;
	float forest = smoothstep(.20,.80,field.a + .54*mottle.g + .22*silt.g);
	vec3 meadow = mix(vec3(.58,.61,.32),vec3(.76,.67,.40),.5+mottle.r);
	vec3 woods = mix(vec3(.20,.36,.225), vec3(.32,.43,.20),.5+mottle.g);
	vec3 brush = texture(groves,p/36.).rgb;
	vec3 parcels = texture(cropland,(p+.13*mottle)/27.).rgb;
	vec3 grass = mix(meadow,parcels,.54*close);
	vec3 green = mix(woods,brush,.45*close);
	vec3 base = mix(grass,green,forest);
	vec3 stone = vec3(.58,.54,.42) + .21*silt.r + .22*mottle.g;
	base = mix(base,stone,.68*smoothstep(.55,1.,elevation+.88*abs(shade)+.18*silt.g));
	base *= 1.0 + .86*shade + .21*mottle.r + .095*silt.g;
	float edge = .27 + .23*mottle.g + .19*silt.g;
	vec3 beach = mix(vec3(.88,.81,.56),vec3(.52,.49,.39),smoothstep(.0,.32,abs(shade)));
	return mix(beach,base,smoothstep(.02,edge+.22,d));
}

// Submerged colonies stay fixed to the shelf. Only the refracted light moves.
// World coordinates keep the patches continuous across the relief tiles.
vec3 reef_water(vec3 water, vec2 p, vec2 mottle, float depth, float hour) {
	float shallow = smoothstep(.57,1.6,depth) * (1.-smoothstep(4.5,7.6,depth));
	if (shallow <= 0.) return water;
	vec2 lagoon = (p-vec2(-754.,3195.))/vec2(54.,27.); // Ishigaki to Iriomote
	vec2 kerama = (p-vec2(-195.,2921.))/vec2(42.,23.);
	vec2 miyako = (p-vec2(-548.,3137.))/vec2(43.,21.);
	float belt = min(dot(lagoon,lagoon),dot(kerama,kerama));
	float habitat = max(1.-smoothstep(.15,1.,belt),.56*(1.-smoothstep(.12,1.,dot(miyako,miyako))));
	if (habitat <= 0.) return water;

	// Explicit mip levels keep the fine tips filtered inside the shallow-water branch.
	float lod = log2(64./camera_zoom);
	vec2 bank = textureLod(pattern,(p+1.6*mottle)/39.,max(0.,lod-2.3)).rg-.5;
	vec2 fork = textureLod(pattern,(p+.74*bank+.35*mottle)/10.,max(0.,lod-.32)).rg-.5;
	float beds = smoothstep(-.02,.16,bank.r+.52*mottle.g+.26*fork.r);
	float ridge = min(abs(fork.r+.35*bank.g),abs(fork.g+.31*mottle.r)+.023);
	float coral = (1.-smoothstep(.017,.098,ridge))*smoothstep(-.13,.11,mottle.r+fork.g);
	float tint = habitat*shallow*smoothstep(2.5,7.5,camera_zoom);
	vec3 bed = mix(vec3(.067,.345,.33),vec3(.49,.72,.56),coral);
	water = mix(water,bed,tint*beds*(.23+.40*coral));

	// Two oblique swells focus sunlight into broken threads. Integer offsets
	// wrap with the same hourly clock as the surface waves.
	vec2 flow = vec2(.84*p.x+.54*p.y,.84*p.y-.54*p.x);
	vec2 lens = textureLod(pattern,flow/9.-vec2(39.,-13.)*hour,max(0.,lod)).rg-.5;
	vec2 ripple = textureLod(pattern,flow.yx/6.+.08*lens+vec2(18.,34.)*hour,max(0.,lod+.42)).rg-.5;
	vec2 lines = abs(lens+.62*ripple);
	float gleam = 1.-smoothstep(.006,.045,min(lines.r,lines.g));
	float sun = gleam*smoothstep(-.04,.19,lens.g-ripple.r)*smoothstep(5.,12.,camera_zoom);
	return water + vec3(.082,.112,.080)*sun*tint*(.26+.74*beds);
}

void fragment() {
	vec2 p = world_point;
	float hour = (preview_clock < 0. ? TIME : preview_clock) / 3600.;
	float close = detailed ? smoothstep(2.5,6.,view_zoom) : 0.;
	vec2 mottle = texture(pattern,p/16.).rg-.5;
	float opacity = 1.;
	vec3 rgb;
	if (!relief_tile) {
		vec2 edge = clamp(p,vec2(0.),sheet_size);
		// Match the original ground's authored rows, including compressed
		// textures with three padding rows. Keep the unclamped mip footprint.
		vec2 uv_scale = 1. / sheet_size;
		if (textureSize(sheet,0) == ivec2(4096,3280)) uv_scale.y *= 3277./3280.;
		vec2 outward = p - edge;
		float distance_out = length(outward);
		vec2 currents = texture(pattern,p/485.).rg-.5;
		// Let the shelf taper and drift instead of stretching one border
		// pixel along the entire western and southern margins.
		float near_view = smoothstep(1.7,5.75,camera_zoom);
		vec2 along = vec2(-outward.y,outward.x);
		edge += along * (1.-near_view) * (.13+.36*currents.g+.18*currents.r);
		edge = clamp(edge,vec2(0.),sheet_size);
		// Widen the footprint offshore so features along the final texel
		// row dissolve into currents rather than being repeated as stripes.
		float spread = min(36.,.43*distance_out) * (1.-near_view);
		float footprint = length(vec2(1./camera_zoom,spread));
		vec3 match = textureGrad(sheet,edge*uv_scale,vec2(uv_scale.x*footprint,0.),vec2(0.,uv_scale.y*footprint)).rgb;
		float basin = smoothstep(260.,2420.,p.x + 320.*currents.g);
		vec3 offshore = mix(vec3(.082,.216,.314),vec3(.066,.174,.259),basin);
		vec3 open_sea = mix(offshore,vec3(.124,.312,.408),near_view);
		open_sea += mix(.024,.047,near_view)*currents.r + .008*mottle.g;
		float reach = mix(370. + 220.*currents.g,120.,near_view);
		rgb = mix(match,open_sea,smoothstep(0.,reach,distance_out));
		if (detailed) {
			rgb = mix(rgb,rgb*vec3(.56,.69,.70)+vec3(.008,.038,.025),1.-smoothstep(4.,14.,view_zoom));
		}
		// Different swells meet on the outer shelf. Keep the existing sheet
		// and the shallow-water mask fixed while bending only the light.
		vec2 wave_pos = p;
		if (southern_chart && wave_detail) {
			float remote = max(smoothstep(7500.,11000.,p.x),smoothstep(3900.,6500.,p.y));
			remote *= smoothstep(.49,3.8,camera_zoom);
			if (remote > 0.) {
				vec2 s = vec2(p.x-.41*p.y,.41*p.x+p.y);
				vec2 shear = textureLod(pattern,s/vec2(147.,241.)+.044*currents,max(0.,log2(4./camera_zoom))).rg-.5;
				wave_pos += remote*(6.*currents+1.95*shear);
			}
		}
		vec4 light = sea_and_sky(wave_pos,hour,camera_zoom,1.,0.,wave_detail);
		rgb = mix(rgb,light.rgb,light.a);
		if (southern_chart) rgb = bluewater(rgb,p,wave_motion ? hour : 0.,currents,mottle);
	} else {
		// 22 map units per encoded distance range, centered at the shore.
		vec4 field = texture(TEXTURE,UV);
		float d = (field.r-.5)*22.;
		float aa = max(.058,min(1.1,fwidth(d)*.56));
		float depth = max(.0,-d);
		float shelf = depth * (1.-.33*mottle.r);
		opacity = 1.-smoothstep(1.35,9.75,shelf);
		if (d < -10.7) opacity = 0.;
		vec3 sand = vec3(.52,.76,.64);
		vec3 water = mix(sand,vec3(.13,.55,.55),smoothstep(.04,1.52,shelf));
		water = mix(water,vec3(.095,.33,.441),smoothstep(1.,5.,shelf));
		water += .06*mottle.g + .04*mottle.r;
		if (detailed && wave_detail && camera_zoom>2.5) {
			water = reef_water(water,p,mottle,depth,hour);
		}
		if (close>0.) {
			vec4 surf = shore_break(depth,p,vec4(0.,.54,.02,1.),hour);
			water = mix(water,surf.rgb,surf.a);
		}
		vec3 land = island(p,field,mottle,d,close);
		rgb = mix(water,land,smoothstep(-aa,aa,d));
		// The small overlap at Tokara already has mainland atmosphere.
		if (camera_zoom < 1.85 && any(notEqual(p,clamp(p,vec2(0.),sheet_size)))) {
			vec4 sky = sea_and_sky(p,hour,camera_zoom,0.,0.,false);
			rgb = mix(rgb,sky.rgb,sky.a);
		}
	}
	COLOR = vec4(rgb,opacity);
}
