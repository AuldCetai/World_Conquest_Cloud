shader_type canvas_item;
render_mode unshaded;
// Static texture coordinates follow each parcel's planting angle. The renderer
// never simulates or advances water and needs no texture readback.
varying vec2 world_point;
void vertex(){world_point=VERTEX;}
float hash2(vec2 p){
	vec3 a=fract(vec3(p.xyx)*vec3(.1031,.1021,.0967));
	a+=dot(a,a.yzx+33.33);
	return fract((a.x+a.y)*a.z);
}
float noise2(vec2 p){
	vec2 i=floor(p);
	vec2 f=fract(p);
	f=f*f*(3.0-2.0*f);
	return mix(mix(hash2(i),hash2(i+vec2(1.,0.)),f.x),
	           mix(hash2(i+vec2(0.,1.)),hash2(i+vec2(1.)),f.x),f.y);
}
void fragment(){
	vec3 c=COLOR.rgb;
	float detail=1.-smoothstep(.07,.16,length(dFdx(world_point)));
	if(UV.y < -15.){
		float n=noise2(world_point*vec2(1.3,3.8));
		float glitter=noise2(world_point*vec2(2.2,21.0)+n);
		c*=.89+.19*n+.08*noise2(world_point*.63);
		c+=vec3(.10,.15,.13)*smoothstep(.7,.91,glitter)*detail;
	}else if(UV.y>15.){
		vec2 uv=UV-vec2(0.,64.);
		float n=noise2(world_point*vec2(2.,2.8));
		float bend = noise2(world_point*.83);
		float lines=sin(uv.y*34.0+2.55*bend+.68*n);
		float tips=noise2(uv*vec2(9.,13.));
		c*=.83+.24*n+.12*tips;
		vec3 shoot=mix(vec3(.39,.55,.18),vec3(.85,.87,.41),tips);
		c=mix(c,shoot,detail*(.12+.48*smoothstep(-.4,.78,lines)));
		c*=1.0-detail*.15*smoothstep(.15,.83,-lines);
	}
	COLOR=vec4(c,COLOR.a);
}
