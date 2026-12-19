shader_type canvas_item;
render_mode unshaded;
uniform sampler2D clouds : filter_linear_mipmap,repeat_enable;
uniform sampler2D noise_map : filter_linear_mipmap,repeat_enable;
uniform float wind = 1.;
uniform float fade = 1.;

vec2 turn(vec2 p,float a){
	float c=cos(a), s=sin(a);
	return mat2(vec2(c,s),vec2(-s,c))*p;
}
void fragment(){
	vec2 p=(UV-.5)*3.;
	float r=length(p);
	// The eye and rain bands rotate together. The slower upper cirrus
	// crosses them in the same direction. Avoid a polar seam at the eye.
	float t=TIME*(6.28318530718/3600.);
	vec2 swirl=turn(p,86.*t-3.85*sqrt(r+.04));
	vec2 drift=texture(noise_map,swirl*.52+vec2(.17,.61)).rg-.5;
	float theta=atan(swirl.y,swirl.x+.00001);
	float ribbons=pow(.5+.5*cos(theta*3.+drift.x*3.1+r*1.6),2.);
	vec3 front=texture(clouds,.37+swirl*.61+drift*.066).rgb;
	vec3 cirrus=texture(clouds,.22+turn(p,68.*t-2.7*r)*1.61).rgb;
	float radius=r+.048*drift.y;
	float eye=smoothstep(.047,.105,radius);
	float wall=1.-smoothstep(.10,.29,radius);
	float core=1.-smoothstep(.16,.76,radius);
	float skirt=1.-smoothstep(.32,1.39,radius);
	float rain=skirt*(.12+ribbons*.71+.37*front.r)+core*.48+wall*.31;
	float vapor=.25+front.r*.46+cirrus.r*.27+drift.y*.23;
	float depth=clamp(rain*eye*(vapor+.45),0.,1.);
	float light=clamp(.24+front.g*.39+cirrus.g*.25+.28*wall+drift.x*.2-.13*p.y,0.,1.);
	vec3 cloud=mix(vec3(.23,.36,.45),vec3(.99,.97,.87),light);
	vec3 sky=mix(vec3(.035,.125,.19),cloud,smoothstep(.09,.54,depth));
	float alpha=max((1.-smoothstep(.02,.91,r))*.29,depth*.90);
	COLOR=vec4(sky,alpha*fade*wind);
}
