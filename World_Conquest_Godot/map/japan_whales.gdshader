shader_type canvas_item;
render_mode unshaded;
uniform vec3 motion;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;

float ring(float r, float d, float w) {
	return 1.-smoothstep(.0,w+max(.012,fwidth(r)),abs(r-d));
}

void fragment() {
	vec2 span=vec2(10.,7.);
	vec2 water=(UV-.5)*span;
	float t=motion.x;
	float calf=motion.y;
	float cycle=mod(t-2.85*calf,17.7+calf*1.17);
	float life=smoothstep(.0,3.8,cycle)*(1.-smoothstep(8.7,13.4,cycle));
	float lit=smoothstep(.1,.92,life);
	float submerge=smoothstep(8.2,11.3,cycle)*(1.-smoothstep(11.6,13.6,cycle));
	float beat=t*(1.9+.41*calf)+2.4*calf;
	// Lift the back out of the water before the flukes follow. Shortening
	// the projected peduncle gives a vertical tail stroke from above.
	vec2 p=water;
	float tail=1.-smoothstep(-2.10,-.3,p.x);
	float swing=sin(beat+p.x*.78);
	p.x-=tail*(.07+.088*swing+.34*submerge);
	p.y-=tail*.139*sin(.79*t+.9*p.x);
	float fin=smoothstep(.47,1.05,abs(p.y))*(1.-smoothstep(.75,1.46,abs(p.x)));
	p.x+=fin*.19*sin(beat*.65+sign(p.y)*.45);
	p.y*=1.+fin*.13*cos(beat*.65+sign(p.y)*.3);
	vec2 uv=p/span+.5;
	vec4 back=texture(TEXTURE,uv);
	float shadow=texture(TEXTURE,uv-vec2(.014,.029)).a;
	vec2 salt=texture(pattern,water*.22-vec2(-.21,.016)*t).rg;
	float wet=clamp(life+.28*submerge*tail-.51*submerge*smoothstep(-1.,1.,p.x),0.,1.);
	vec3 skin=mix(vec3(.032,.21,.286),back.rgb,wet*.93);
	skin+=vec3(.098,.147,.147)*wet*smoothstep(.5,.83,salt.g);
	float alpha=back.a*(.082+.91*wet);
	float shade=shadow*.22*life*(1.-alpha);
	vec3 rgb=skin*alpha+shade*vec3(.023,.12,.17);
	alpha+=shade;

	// Bow waves ease outwards into two broken trails. The spout ring
	// remains anchored where the animal exhaled as the pod swims on.
	float aft=2.24-water.x;
	float w=.26+.26*sqrt(max(.0,aft))+.065*aft+(salt.r-.5)*.24;
	float foam=ring(abs(water.y),w,.077)*smoothstep(-.30,.53,aft)*(1.-smoothstep(1.,6.15,aft));
	float wake=ring(abs(water.y),w+.18,.042)*smoothstep(.03,1.45,aft)*(1.-smoothstep(2.,6.8,aft));
	float spray_age=cycle-3.83;
	vec2 at=water-vec2(1.13-.96*spray_age,0.);
	float radial=length(at)+(salt.r-.5)*.12;
	float ring_a=ring(radial,.16+.58*spray_age,.073);
	float ring_b=ring(radial,.06+.41*spray_age,.046);
	float ripple=(ring_a+.60*ring_b)*smoothstep(-.12,.4,spray_age)*(1.-smoothstep(.61,2.52,spray_age));
	float spray=smoothstep(.0,.36,spray_age)*(1.-smoothstep(.45,1.46,spray_age));
	vec2 jet=at+vec2(-.39,.69)*spray_age;
	vec2 mist=texture(pattern,jet*.47+vec2(.0,.24)*t).rg;
	float radius=.11+max(.0,spray_age)*.60;
	vec2 plume=jet+vec2(mist.r-.5,mist.g-.5)*.24;
	float vapor=1.-smoothstep(.0,radius,length(plume)*(.85+mist.r*.58));
	float nozzle=length((water-vec2(1.13,-.11))*vec2(1.26,.62));
	vapor+=.72*(1.-smoothstep(.0,.21,nozzle))*smoothstep(.0,.41,.83-spray_age);
	float froth=(.72*foam+.49*wake)*lit+.55*ripple;
	float glint=smoothstep(.26,.65,salt.g);
	float white=clamp(froth*(.14+.68*glint)+1.34*vapor*spray*(.53+mist.y),0.,.98);
	rgb=mix(rgb,vec3(.90,.989,.96),white);
	alpha=mix(alpha,1.,white);
	COLOR=vec4(rgb/max(alpha,.00001),alpha*motion.z);
}
