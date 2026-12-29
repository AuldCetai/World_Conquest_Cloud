shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap,repeat_enable;
uniform bool motion = true;
uniform float zoom = 1.;
varying vec2 point;

void vertex(){
	point = VERTEX;
}
void fragment(){
	float time = motion ? TIME/3600. : 0.;
	vec2 low = texture(pattern,point/22.).rg-.5;
	vec2 wisps = texture(pattern,point/5.+.14*low).rg-.5;
	vec2 fine = texture(pattern,point/1.94+vec2(34.,-16.)*time+.12*wisps).rg-.5;
	float energy = smoothstep(-.245,.23,low.g+.41*wisps.r+.11*fine.r);
	float d = UV.x;
	// Filter in the unwrapped phase. A whole wave within a pixel
	// should converge to its average instead of flashing white on bends.
	float phase = 1.68*d + .71*low.r+.166*wisps.g+.084*fine.r + 398.*time;
	float roll = fract(phase);
	float edge = min(roll,1.-roll);
	float footprint = fwidth(phase);
	float aa = clamp(footprint*.57,.026,.186);
	float coherent = 1.-smoothstep(.16,.62,footprint);
	float breaker = 1.-smoothstep(.061-aa,.061+aa,edge);
	breaker = mix(.122,breaker,coherent);
	float lace = 1.-smoothstep(.039,.20,abs(wisps.r+.44*fine.g+.32*low.g));
	float wash = 1.-smoothstep(.022,.20+.26*wisps.r+.093*low.r,d);
	float wave = energy*(.42*breaker+.21*lace*mix(.36,1.-smoothstep(.04,.32,edge),coherent));
	// Advancing foam and a much softer retreating sheet of water share
	// one coast distance. Keep white caps subdued among Antarctic floes.
	float tide = .5+.5*sin(TAU*(201.*time+.68*low.r+.21*wisps.g));
	float retreat = 1.-smoothstep(.012,.14+.14*tide,d+.06*fine.r);
	float pack = smoothstep(14820.,17160.,point.y);
	float fade = (1.-smoothstep(.35,1.,d))*smoothstep(1.2,3.8,zoom);
	float foam = (.051 + .255*wash + .145*retreat + .113*lace + wave)*fade*(1.-.60*pack)*(1.-smoothstep(16750.,18400.,point.y));
	vec3 shine = mix(vec3(.48,.78,.70),vec3(.98,.987,.88),clamp(.15+.45*wash+.3*breaker+.34*lace,0.,1.));
	COLOR = vec4(shine,foam*COLOR.a);
}
