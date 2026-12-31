shader_type canvas_item;
render_mode unshaded;

uniform sampler2D province_state : filter_nearest, repeat_disable;
uniform float province_count = 1.;
uniform float zoom = 1.;
varying float province;
varying float side;
varying float strength;

void vertex(){
	float id = round(COLOR.r*255.)*256.+round(COLOR.g*255.);
	float flags = round(COLOR.b*255.);
	float tier = floor(flags*.5);
	province = id;
	float start = tier < 1. ? .62 : (tier < 2. ? 1.15 : (tier < 3. ? 1.75 : 2.62));
	strength = smoothstep(start,start+.85,zoom)*(1.-smoothstep(3.35,5.7,zoom));
	strength *= 1.-tier*.105;
	side = mod(flags,2.)*2.-1.;
	float extent = (1.86+.15*min(zoom,3.3)-tier*.13)*sqrt(strength);
	VERTEX += UV * (extent/max(.01,zoom));
}

void fragment(){
	int key = int(round(province));
	vec3 status = texelFetch(province_state, ivec2(key % int(province_count),key / int(province_count)),0).rgb;
	float d = abs(side);
	float core = 1.-smoothstep(.20,.64,d);
	float alpha = 1.-smoothstep(.54,.99,d);
	vec3 face = mix(vec3(.82,.693,.498),vec3(.90,.82,.648),status.r);
	face = mix(face,vec3(.996,.865,.536),status.b);
	vec3 tone = mix(vec3(.334,.263,.173),face,core);
	COLOR = vec4(tone,alpha*strength*status.g*.83);
}
