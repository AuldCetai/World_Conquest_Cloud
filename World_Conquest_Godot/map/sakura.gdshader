shader_type canvas_item;
render_mode unshaded;
uniform vec2 camera_zoom = vec2(1.);
uniform float seconds;
varying float fade;
varying float tint;
void vertex() {
	vec4 seed=INSTANCE_CUSTOM;
	float cycle=fract(seed.x+seconds/(6.7+seed.y*3.25));
	float twist=seconds*(2.5+seed.w*1.83)+seed.z*TAU;
	float gust=sin(seconds*1.32+seed.y*5.);
	float spin=twist*.63+gust;
	mat2 rot=mat2(vec2(cos(spin),sin(spin)),vec2(-sin(spin),cos(spin)));
	vec2 drift=vec2(8.7+seed.z*5.,-2.9+seed.w*4.)*cycle;
	drift+=vec2(.31*gust,.57*sin(twist*.6)+.34*sin(twist*1.18))*(.45+cycle);
	float roll=.22+.78*abs(cos(twist));
	float diam=max(.211,2.6/camera_zoom.x)*(.78+.36*seed.w);
	VERTEX=drift+rot*(VERTEX*diam*vec2(1.,.72*roll));
	fade=smoothstep(.02,.16,cycle)*(1.-smoothstep(.59,.98,cycle))*(.49+.32*roll)*smoothstep(5.5,10.5,camera_zoom.y);
	tint=seed.z*.65+roll*.35;
}
void fragment() {
	vec2 s=UV*2.-1.;
	float d=length(s*vec2(1.,1.-.24*s.x));
	vec3 pink=mix(vec3(.99,.50,.61),vec3(1.,.95,.91),tint);
	COLOR=vec4(pink,fade*(1.-smoothstep(.48,.98,d)));
}
