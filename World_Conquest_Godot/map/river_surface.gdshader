shader_type canvas_item;
render_mode unshaded;

uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform bool bank_pass = false;
uniform float closeup = 0.0;
uniform float atlas_width = 0.0;
// Optional for surveyed channels whose final station is zero at the sea.
uniform bool estuary_fade = false;
varying vec2 map_point;
varying float cap_offset;

void vertex() {
	if (atlas_width > 0. && COLOR.b>.02 && (abs(UV.x) > .001 || abs(COLOR.r-.5) > .01)) {
		float direction = ((COLOR.b-.04)/.96-.5)*TAU;
		VERTEX += vec2(cos(direction),sin(direction))*(bank_pass ? 1.65 : .92)*atlas_width;
	}
	// Green marks the surveyed outlet variants. All other reaches and
	// shared caps use the middle value. Collapse the unused strip in place.
	if ((COLOR.g < 0.25 && closeup > 0.0) || (COLOR.g > 0.75 && closeup == 0.0)) {
		VERTEX = vec2(0.0);
	}
	map_point = VERTEX;
	cap_offset = COLOR.r*2.0-1.0;
}

void fragment() {
	// UV.x is cross-stream position. UV.y increases toward the receiving
	// waterbody, with the same station on both sides of each river junction.
	float edge = length(vec2(UV.x,cap_offset));
	float footprint = max(length(dFdx(map_point)),length(dFdy(map_point)));
	float detail = 1.0 - smoothstep(0.15,0.66,footprint);
	vec2 tufts = texture(pattern,map_point/21.0).rg;
	vec2 grit = texture(pattern,map_point/6.4).rg;
	float bank_grain = tufts.g;
	float fine_grain = grit.r;
	float fringe = (bank_grain-.5)*.24 + (fine_grain-.5)*.12;
	float gravel = smoothstep(.44,.67,tufts.r*.63 + grit.g*.37);
	float lip = (.43 + 1.48*fringe + .18*(grit.g-.5));
	float aa = clamp(fwidth(edge)*.62,.015,.42);
	float outline = 1.0-smoothstep(1.0-1.42*aa,1.0+.58*aa,edge);
	float opacity = COLOR.a;
	if (estuary_fade) {
		float tide = smoothstep(-1.48, .04, UV.y);
		opacity *= 1.0 - (bank_pass ? smoothstep(-2.2,-.42,UV.y) : tide*tide);
	}
	if (bank_pass) {
		// Irregular, stationary damp earth and gravel fade to transparent land.
		float soak = 1.0-smoothstep(.32+fringe,.99,edge);
		vec3 earth = mix(vec3(.29,.32,.24),vec3(.60,.54,.39),bank_grain*.64+fine_grain*.36);
		if (closeup > 0.0) {
			// Patches of light shingle alternate with low olive rushes.
			// Everything on the bank uses stationary world-space noise.
			float edge_fade = 1.0-smoothstep(min(lip+.06,.84),1.0,edge);
			float tufts_light = smoothstep(.36,.71,grit.r*.56+grit.g*.44);
			vec3 rush = mix(vec3(.18,.295,.144),vec3(.53,.60,.28),tufts_light);
			vec3 sand = mix(vec3(.54,.50,.31),vec3(.87,.805,.568),tufts_light);
			vec3 margin = mix(rush,sand,gravel);
			float shade = .72+.28*smoothstep(.41,.70,edge);
			earth = mix(earth,margin * shade,closeup);
			soak = mix(soak,edge_fade*1.28,closeup);
		}
		float atlas = smoothstep(.01,.27,atlas_width);
		earth = mix(earth,vec3(.82,.737,.52),atlas*.85);
		COLOR = vec4(earth,opacity*mix(soak,.77,atlas)*outline*.82);
	} else {
		float thalweg = abs(UV.x+(bank_grain-.5)*.36*detail);
		float core = 1.0-smoothstep(.16,.91+fringe*.32,max(thalweg,abs(cap_offset)));
		vec3 water = mix(vec3(.52,.63,.54),vec3(.225,.445,.495),core);
		float hour = TIME/3600.0;
		float across = UV.x*.38 + (bank_grain-.5)*.28;
		float current = texture(pattern,vec2(UV.y/20.0-108.0*hour,across)).g;
		float eddies = texture(pattern,vec2(UV.y/10.0-151.0*hour,across*1.77+UV.y*.012)).r;
		float glint = smoothstep(.54,.77,.62*current+.38*eddies);
		// Broken, bowed wavelets travel down the channel. The advected
		// field breaks them into occasional highlights instead of bars.
		float turns = UV.y*.44 + UV.x*(UV.x+.38)*.17 + .29*bank_grain - 772.0*hour;
		float dist = abs(fract(turns)-.5);
		// Subpixel ripples retain their coverage as the channel recedes.
		float span = max(.034,fwidth(turns));
		float crest = clamp(min(.5+(.04-dist)/span,.08/span),.0,1.0);
		float glimmer = crest*smoothstep(.42,.71,eddies)*(.33+.67*core);
		water += (vec3(.22,.25,.23)*glint*(.24+.76*core) + vec3(.19,.22,.20)*glimmer)*detail;
		water *= 1.0 + detail*((current-.5)*.14+(fine_grain-.5)*.04);
		float shallows = 1.0-.65*smoothstep(.61+fringe*.25,1.0,edge);
		if (closeup > 0.0) {
			// Speckled gravel bars intrude from one side of the channel.
			// Restrict the moving highlights to the deeper water.
			float shoal = smoothstep(.28,.92,edge+gravel*.26-fringe);
			vec3 stream = mix(vec3(.095,.35,.43),vec3(.238,.59,.56),shoal);
			vec3 shelf = mix(vec3(.42,.60,.442),vec3(.798,.745,.52),gravel);
			stream = mix(stream,shelf,shoal*shoal*.72);
			stream += (.5+.5*core)*(vec3(.21,.29,.26)*glint+vec3(.295,.33,.31)*glimmer);
			stream *= 1.0 + (current-.5)*.20 + (fine_grain-.5)*.10;
			water = mix(water,stream,closeup);
			float margin = .78 + fringe*.95 - .13*gravel;
			shallows = mix(shallows,1.12*(1.0-smoothstep(margin-.12,margin+.17,edge)),closeup);
		}
		water = mix(water,vec3(.081,.284,.342),smoothstep(.01,.27,atlas_width)*.75);
		COLOR = vec4(water,opacity*outline*shallows);
	}
}
