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
	float lake = shore_parameters.b;
	float coarse = noise2(world_point/13.7);
	float local = noise2(world_point/3.1+vec2(37.4,11.8));
	float grit = noise2(world_point/0.61+vec2(91.2,46.7));
	float rock = clamp(shore_parameters.a+(coarse-0.5)*0.25,0.0,1.0);
	// Narrow turns can be shorter than one quantized vertex-color step.
	float land_width = max(.004, shore_parameters.r*2.0);
	float water_width = max(.016, shore_parameters.g*8.0);
	// Bounded, static micro-bays and rocky points. No moving land, sine rings,
	// periodically repeated strips, or displacement of geographic masks.
	float waterline = (local-0.5)*0.12+(grit-0.5)*0.04;
	float d = UV.x-waterline;
	float variation = 0.78+0.44*noise2(world_point/5.3+vec2(12.1,83.5));
	land_width *= variation;
	water_width *= 0.75+0.5*coarse;
	vec3 base = texture(ground_texture,world_point/world_size).rgb;
	vec4 detail = texture(micro_material,world_point/16.0);
	float grain = (detail.r-0.5)*0.10+(detail.a-0.5)*0.12;
	vec3 sand = mix(base,vec3(0.61,0.59,0.45),0.50)*(1.0+grain);
	vec3 stones = mix(base,vec3(0.36,0.39,0.34),0.55)*(0.94+0.16*detail.a);
	vec3 bank = mix(sand,stones,rock);
	bank = mix(bank,mix(base,vec3(0.35,0.42,0.30),0.32),lake*0.58);
	float alpha;
	vec3 pigment;
	if (d >= 0.0) {
		alpha = (1.0-smoothstep(0.0,land_width,d))*(0.48-0.10*rock);
		float damp = 1.0-smoothstep(0.0,max(0.09,land_width*0.35),d);
		pigment = bank*(1.0-0.13*damp);
	} else {
		float reach = 1.0-smoothstep(0.0,water_width,-d);
		alpha = reach*reach*(0.28-0.08*rock);
		vec3 shoal = mix(vec3(0.29,0.49,0.49),vec3(0.31,0.49,0.45),lake);
		// A quiet water pigment avoids amplifying land colours in coarse DEM
		// coastal texels. No ornamental outlines or painted foam bands.
		pigment = shoal;
	}
	float edge = smoothstep(-water_width,-water_width+max(fwidth(UV.x),0.02),d);
	alpha *= edge*(0.40+0.60*smoothstep(0.6,3.0,view_zoom));
	COLOR = vec4(pigment,alpha);
}
