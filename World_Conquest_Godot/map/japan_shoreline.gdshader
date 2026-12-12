shader_type canvas_item;
render_mode unshaded;
uniform sampler2D ground_texture : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D micro_material : filter_linear_mipmap, repeat_enable;
uniform vec2 world_size = vec2(3000.0, 2400.0);
uniform float view_zoom = 1.0;
varying vec2 world_point;
varying vec4 shore_parameters;

float hash2(vec2 point) {
	vec2 p = fract(point * vec2(0.1031, 0.1030));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x);
}
float noise2(vec2 point) {
	vec2 cell = floor(point);
	vec2 f = fract(point);
	f = f*f*(3.0-2.0*f);
	return mix(mix(hash2(cell),hash2(cell+vec2(1.0,0.0)),f.x),
		mix(hash2(cell+vec2(0.0,1.0)),hash2(cell+vec2(1.0)),f.x),f.y);
}
void vertex() {
	world_point = VERTEX;
	shore_parameters = COLOR;
}
void fragment() {
	float coarse = noise2(world_point/13.7);
	float local = noise2(world_point/3.1+vec2(37.4,11.8));
	float grit = noise2(world_point/0.61+vec2(91.2,46.7));
	float rock = clamp(shore_parameters.a+(coarse-0.5)*0.25,0.0,1.0);
	// A fixed subpixel edge detail follows the coast as the camera moves.
	float waterline = (local-0.5)*0.12+(grit-0.5)*0.04;
	float d = UV.x-waterline;
	float footprint = fwidth(UV.x);
	// Match the base layer's three padded rows on block-compressed desktops.
	vec2 ground_uv = world_point/world_size;
	if (textureSize(ground_texture,0)==ivec2(4096,3280)) {
		ground_uv.y *= 3277.0/3280.0;
	}
	vec3 base = texture(ground_texture,ground_uv).rgb;
	vec4 detail = texture(micro_material,world_point/16.0);
	float grain = (detail.r-0.5)*0.10+(detail.a-0.5)*0.12;
	float alpha;
	vec3 pigment;
	if (shore_parameters.b > 0.75) {
		// The historical lake beds retain their original narrow wet margins.
		float land_width = max(.004,shore_parameters.r*2.0);
		float water_width = max(.016,shore_parameters.g*8.0);
		land_width *= 0.78+0.44*noise2(world_point/5.3+vec2(12.1,83.5));
		water_width *= 0.75+0.5*coarse;
		// Continuous coverage across the waterline avoids a hard color
		// jump on lake pixels as the camera moves by a fraction of a tile.
		float aa = clamp(.68*footprint,.018,.28);
		float land = smoothstep(-aa,aa,d);
		vec3 sand = mix(base,vec3(0.61,0.59,0.45),0.50)*(1.0+grain);
		vec3 stones = mix(base,vec3(0.36,0.39,0.34),0.55)*(0.94+0.16*detail.a);
		vec3 bank = mix(mix(sand,stones,rock),mix(base,vec3(0.35,0.42,0.30),0.32),0.58);
		float damp = 1.0-smoothstep(0.0,max(0.09,land_width*0.35),d);
		float reach = 1.0-smoothstep(0.0,water_width,-d);
		float dry_alpha = (1.0-smoothstep(0.0,land_width,d))*(0.48-0.10*rock);
		alpha = mix(reach*reach*(0.28-0.08*rock),dry_alpha,land);
		pigment = mix(vec3(0.31,0.49,0.45),bank*(1.0-0.13*damp),land);
		float edge = smoothstep(-water_width,-water_width+max(footprint,0.02),d);
		alpha *= edge*(0.40+0.60*smoothstep(0.6,3.0,view_zoom));
	} else {
		// Extend paint across the old polygon edge (UV.y), then feather
		// into the existing map. The blue channel opens river estuaries.
		float beach = max(.01,shore_parameters.r*5.0);
		float shallows = max(.01,shore_parameters.g*8.0);
		float aa = clamp(.72*footprint,.048,.52);
		float edge_land = min(beach*.79,.53+max(0.0,UV.y));
		float edge_sea = min(shallows*.84,.84+max(0.0,-UV.y)*1.24);
		float land_fade = 1.0-smoothstep(edge_land,beach,UV.x);
		float sea_fade = 1.0-smoothstep(edge_sea,shallows,-UV.x);
		float land = smoothstep(-aa,aa,d);
		float margin = (.24+.59*local+.21*grit)*(1.0-.52*rock);
		float dry = smoothstep(-.05,margin,d);
		float wet = smoothstep(.0,margin*1.95,-d);
		vec3 sand = mix(vec3(.686,.645,.50),vec3(.39,.405,.345),rock);
		vec3 inland = mix(vec3(.48,.50,.345),base,.43);
		vec3 bank = mix(sand*(.83+.17*dry),inland,smoothstep(.18*margin,1.80*margin,d));
		vec3 lagoon = mix(vec3(.36,.58,.56),vec3(.281,.507,.55),wet);
		float wash = smoothstep(.38,.83,grit*.44+local*.56)*(1.0-smoothstep(.0,.31,abs(d+.13)));
		lagoon += vec3(.115,.108,.092)*wash;
		pigment = mix(lagoon*(1.0+.045*(local-.5)),bank*(1.0+grain*1.94),land);
		float estuary = smoothstep(.015,.39,shore_parameters.b);
		alpha = (1.-estuary)*land_fade*sea_fade*(.48+.52*smoothstep(.5,3.,view_zoom));
	}
	COLOR = vec4(pigment,alpha);
}
