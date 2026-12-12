shader_type canvas_item;
render_mode unshaded;

uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform bool bank_pass = false;
varying vec2 map_point;
varying float cap_offset;

void vertex() {
	map_point = VERTEX;
	cap_offset = COLOR.r*2.0-1.0;
}

void fragment() {
	// UV.x is cross-stream position. UV.y increases toward the receiving
	// waterbody, with the same station on both sides of each river junction.
	float edge = length(vec2(UV.x,cap_offset));
	float footprint = max(length(dFdx(map_point)),length(dFdy(map_point)));
	float detail = 1.0 - smoothstep(0.15,0.66,footprint);
	float bank_grain = texture(pattern,map_point/21.0).g;
	float fine_grain = texture(pattern,map_point/6.4).r;
	float fringe = (bank_grain-.5)*.24 + (fine_grain-.5)*.12;
	float aa = clamp(fwidth(edge)*.62,.015,.42);
	float outline = 1.0-smoothstep(1.0-1.42*aa,1.0+.58*aa,edge);
	float opacity = COLOR.a;
	if (bank_pass) {
		// Irregular, stationary damp earth and gravel fade to transparent land.
		float soak = 1.0-smoothstep(.32+fringe,.99,edge);
		vec3 earth = mix(vec3(.29,.32,.24),vec3(.60,.54,.39),bank_grain*.64+fine_grain*.36);
		COLOR = vec4(earth,opacity*soak*outline*.82);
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
		COLOR = vec4(water,opacity*outline*shallows);
	}
}
