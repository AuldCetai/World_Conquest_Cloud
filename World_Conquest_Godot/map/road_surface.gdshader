shader_type canvas_item;
render_mode unshaded;
varying vec2 world_point;
varying float province_index;
varying float round_cap;
varying float layer_alpha;
uniform sampler2D province_state : filter_nearest, repeat_disable;
uniform float province_count = 1.0;
uniform vec4 base_color : source_color = vec4(.71,.65,.53,.80);
uniform bool shoulder = false;

float random_value(vec2 point) {
	return fract(sin(dot(point, vec2(127.1, 311.7))) * 43758.5453);
}

float soil_grain(vec2 point) {
	vec2 cell = floor(point);
	vec2 local = fract(point);
	local = local * local * (3.0 - 2.0 * local);
	return mix(mix(random_value(cell), random_value(cell + vec2(1.0, 0.0)), local.x),
		mix(random_value(cell + vec2(0.0, 1.0)), random_value(cell + vec2(1.0)), local.x), local.y);
}

void vertex() {
	world_point = VERTEX;
	province_index = round(COLOR.r*255.0)*256.0+round(COLOR.b*255.0);
	round_cap=COLOR.g;
	layer_alpha=COLOR.a;
}

void fragment() {
	vec2 status=texture(province_state,vec2((province_index+.5)/province_count,.5)).rg;
	float edge = mix(abs(UV.x),length(UV),round_cap);
	float grain = soil_grain(world_point * 2.7);
	// Worn soil blends into the verge; it is not an opaque painted ribbon.
	float feather = smoothstep(0.48 + grain * 0.08, 1.0, edge);
	float paved=status.r*(shoulder?0.0:1.0);
	// A continuous compacted-stone bed carries the road. Slab seams are a
	// restrained detail, analytically filtered before they become sub-pixel.
	vec2 stone_uv=world_point*5.0;
	stone_uv.x+=mod(floor(stone_uv.y),2.0)*.5;
	vec2 stone_cell=floor(stone_uv);
	vec2 local=fract(stone_uv);
	vec2 derivative=fwidth(stone_uv);
	float pixel_span=1.0/max(.001,max(derivative.x,derivative.y));
	float detail=smoothstep(1.6,3.4,pixel_span);
	float separation=min(min(local.x,1.0-local.x),min(local.y,1.0-local.y));
	float aa=max(.025,max(derivative.x,derivative.y)*.65);
	float seam=(1.0-smoothstep(.025,.025+aa,separation))*detail;
	float stone_shade=mix(.97,1.04,random_value(stone_cell));
	vec3 bed=vec3(.62,.60,.55)*mix(.98,1.02,grain);
	vec3 stone=mix(bed*stone_shade,bed*.88,seam*.55);
	vec3 pigment=mix(base_color.rgb*mix(.94,1.04,grain),stone,paved);
	float edge_fade=mix(feather,smoothstep(.80,1.0,edge),paved);
	float opacity=mix(base_color.a*mix(.70,1.0,grain),.96,paved);
	COLOR=vec4(pigment,opacity*(1.0-edge_fade)*layer_alpha*status.g);
}
