shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform int layer = 0;
varying vec2 world_point;

void vertex() {
	world_point = VERTEX;
}

void fragment() {
	vec2 stream = texture(pattern,world_point/31.).rg-.5;
	vec2 ripple = texture(pattern,world_point/vec2(4.,1.8)+.12*stream).rg-.5;
	float cool = smoothstep(9800.,12400.,world_point.y);
	// Keep the low shore translucent. Dark uniform borders hid narrow
	// tidal cuts and gave the rivers a constant-width outline at 24x.
	vec3 bank = mix(vec3(.215,.283,.158),vec3(.633,.597,.398),.57+.66*stream.g);
	vec3 river = mix(vec3(.127,.393,.392),vec3(.193,.436,.524),cool);
	vec3 lake = mix(vec3(.103,.307,.343),vec3(.111,.323,.411),cool);
	bool inlet = world_point.x < -5900. && world_point.y > 4800. && world_point.y < 5114.;
	float tide = inlet ? 1. : 1.-smoothstep(.42,3.8,distance(world_point,vec2(-4827.,6377.8)));
	float flecks = smoothstep(.19,.36,ripple.r+.28*stream.g);
	float pebbles = smoothstep(-.13,.23,ripple.g+.71*stream.r);
	vec3 rgb;
	float opacity;
	if (layer == 0) {
		rgb = mix(bank,vec3(.737,.709,.534),tide)+.13*stream.r+.12*ripple.g;
		opacity = (.112+.245*pebbles+.14*stream.y)*(1.-.52*tide);
	} else {
		rgb = layer == 1 ? river : lake;
		rgb = mix(rgb,vec3(.345,.656,.625),tide);
		rgb += mix(.103,.057,tide)*stream.r+.056*ripple.g+flecks*mix(.091,.059,tide);
		opacity = layer == 1 ? .814+.13*stream.y+.066*ripple.g : .58+.25*stream.x+.13*ripple.g;
		opacity = mix(opacity,.979,tide);
	}
	COLOR = vec4(rgb,COLOR.a*opacity);
}
