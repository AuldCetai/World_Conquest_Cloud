shader_type canvas_item;
render_mode unshaded;

// UV.x crosses the water, UV.y increases with surveyed downstream distance.
// Every vertex contains a precomputed heading and a basin-specific silt tint.
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform bool bank_pass = false;
uniform float closeup = 0.0;
uniform float atlas_width = 0.0;
uniform bool estuary_fade = false;
varying vec2 world;
varying float sediment;

void vertex() {
	if (atlas_width > 0. && COLOR.b>.02) {
		float a = ((COLOR.b-.04)/.96-.5)*TAU;
		VERTEX += vec2(cos(a),sin(a))*(bank_pass ? 1.65 : .92)*atlas_width;
	}
	world = VERTEX;
	sediment = COLOR.g;
}

float ripple(float phase, float weight) {
	float distance_to_crest = abs(fract(phase)-.5);
	float aa = max(fwidth(phase)*.55,.015);
	return 1.-smoothstep(weight-aa,weight+aa,distance_to_crest);
}

void fragment() {
	float edge = abs(UV.x);
	float atlas = smoothstep(.01,.27,atlas_width);
	float aa = clamp(fwidth(edge)*.67,.013,.48);
	float detail = 1.-smoothstep(.15,.64,max(length(dFdx(world)),length(dFdy(world))));
	float alpha = COLOR.a * (1.-smoothstep(1.-1.4*aa,1.+.54*aa,edge));
	if (estuary_fade) {
		float tide = smoothstep(-1.48,.04,UV.y);
		alpha *= 1.-(bank_pass ? smoothstep(-2.2,-.42,UV.y) : tide*tide);
	}
	vec2 patch = texture(pattern,world/19.4).gr;
	vec2 grain = texture(pattern,world/5.6).rg;
	float grit = .58*grain.g+.42*patch.g;
	float fringe = (grit-.5)*.23+(grain.r-.5)*.084;
	float gravel = smoothstep(.43,.69,grit);
	if (bank_pass) {
		vec3 reeds = mix(vec3(.168,.278,.131),vec3(.547,.598,.287),patch.r);
		vec3 soil = mix(vec3(.365,.324,.236),vec3(.848,.769,.536),grain.r);
		vec3 bank = mix(reeds,soil,.26+.74*gravel);
		bank *= .89+.12*smoothstep(.57,.84,edge);
		float coverage = 1.-smoothstep(.37+fringe,.998,edge);
		bank = mix(bank,vec3(.815,.737,.522),atlas*.84);
		COLOR = vec4(bank,alpha*mix(coverage,.67,atlas));
	} else {
		float contour = abs(UV.x + .26*(patch.r-.5)*detail);
		float core = 1.-smoothstep(.26,.97+fringe,contour);
		vec3 deep = mix(vec3(.080,.317,.406),vec3(.296,.513,.511),sediment);
		vec3 shallows = mix(vec3(.247,.553,.534),vec3(.543,.652,.48),sediment);
		vec3 water = mix(shallows,deep,core);
		vec3 shelf = mix(vec3(.35,.566,.425),vec3(.848,.761,.53),gravel);
		float bar = smoothstep(.58,.98,edge+.12*(gravel-.5)-fringe);
		water = mix(water,shelf,bar*(.45+.34*closeup));
		// Two downstream layers and broken wave fronts. Bends pull the current
		// into the deeper centre. The bank pattern remains fixed under both.
		float hour = TIME/3600.;
		float side = UV.x+.18*(patch.r-.5);
		vec2 stretch = vec2(UV.y/15.-171.*hour,side*.73);
		vec2 current = texture(pattern,stretch).rg;
		vec2 eddy = texture(pattern,vec2(UV.y/7.9-239.*hour,side*1.53+UV.y*.018)).gr;
		float meander = .26*side*side+.16*(current.g-.5);
		float crest = ripple(UV.y*.54+meander-1089.*hour,.037);
		float ripple2 = ripple(UV.y*.93+meander*1.2+eddy.g*.13-1594.*hour,.036);
		float glimmer = smoothstep(.51,.78,.62*current.g+.38*eddy.r);
		float broken = smoothstep(.38,.66,.42*current.r+.58*eddy.g);
		float white = .37*glimmer+.49*crest*broken+.24*ripple2*glimmer;
		float shoals = smoothstep(.49,.74,contour)*gravel;
		float foam = shoals*smoothstep(.54,.75,eddy.r*.74+grain.g*.26);
		water += detail*vec3(.284,.333,.301)*(white*(.34+.66*core)+.58*foam);
		water *= 1.+detail*((current.r-.5)*.22+(grain.r-.5)*.066);
		water = mix(water,vec3(.081,.284,.342),atlas*.78);
		float lip = smoothstep(.67+fringe,.99,edge);
		COLOR = vec4(water,alpha*(1.-lip*(.64+.26*closeup)));
	}
}
