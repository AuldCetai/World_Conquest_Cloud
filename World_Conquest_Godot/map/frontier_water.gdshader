shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform float winter = 1.;
varying vec2 p;
void vertex(){p=VERTEX;}
void fragment(){
	float px=max(.01,fwidth(p.x));
	float shore=abs(UV.y);
	vec2 flow=vec2(UV.x*.067-TIME*.087,UV.y*.31);
	float band=texture(pattern,flow).g;
	float depth=texture(pattern,p/65.).r;
	vec3 channel=mix(vec3(.086,.251,.31),vec3(.174,.431,.476),depth);
	if(COLOR.r>.5){
		// Still water has no imposed downstream direction.
		band=texture(pattern,p/vec2(12.,3.6)+vec2(TIME*.019,0.)).g;
		channel*=vec3(.92,1.,1.05);
	}
	channel+=vec3(.23,.275,.21)*smoothstep(.52,.81,band)*(1.-smoothstep(.4,2.,px));
	channel=mix(channel,vec3(.398,.493,.344),smoothstep(.45,.87,shore));
	float ice=smoothstep(49.,61.,45.8-p.y*.00670833)*smoothstep(.45,.95,winter);
	float seams=texture(pattern,p/13.).r;
	vec3 glaze=mix(vec3(.35,.545,.63),vec3(.73,.829,.85),depth*.66+seams*.36);
	glaze+=vec3(.205)*smoothstep(.53,.87,shore);
	channel=mix(channel,glaze,ice);
	COLOR=vec4(channel,1.-smoothstep(.57,1.,shore));
}
