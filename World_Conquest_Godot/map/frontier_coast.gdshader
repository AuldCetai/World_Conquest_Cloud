shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap,repeat_enable;
uniform float view_zoom = 1.;
uniform float winter = 1.;
varying vec2 world;
#include "res://map/sea_motion.gdshaderinc"

void vertex(){world=VERTEX;}
void fragment(){
	vec2 p = world;
	float lat = 45.8-p.y*.00670833;
	float hour = TIME/3600.;
	float d = texture(TEXTURE,UV).r*12.14286;
	vec2 silt = texture(pattern,p/23.).rg-.5;
	float shelf = d*(1.+.26*silt.x);
	float cold = smoothstep(48.,66.,lat);
	float opacity = 1.-smoothstep(.85,11.8,shelf);
	vec3 sand = mix(vec3(.773,.753,.511),vec3(.692,.786,.813),cold);
	vec3 reef = mix(vec3(.128,.548,.526),vec3(.142,.371,.449),cold);
	vec3 water = mix(sand,reef,smoothstep(.22,1.31,shelf));
	water = mix(water,vec3(.067,.277,.37),smoothstep(1.33,6.1,shelf));
	water += vec3(.083,.127,.106)*silt.g;
	float ice = smoothstep(.44,.8,cold*winter+.23*silt.x-.034*d);
	if(view_zoom>2.5) {
		vec4 surf=shore_break(d,p,vec4(.0,.48,.015,1.),hour);
		water=mix(water,surf.rgb,surf.a*.9);
	}
	vec3 frost=vec3(.743,.843,.87)+.14*silt.g;
	water=mix(water,frost,ice);
	COLOR=vec4(water,opacity);
}
