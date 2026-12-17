shader_type canvas_item;
render_mode unshaded, blend_disabled;

// Bake the view from overhead, including light scattered along a slant path
// towards the sun. The live map only has to advect the resulting optical data.
uniform sampler2D random_lattice : repeat_enable, filter_linear;
uniform sampler2D currents : repeat_enable, filter_linear_mipmap;

// Two adjacent volume slices occupy the two channels at the same address.
float field(vec3 p, float period) {
	vec3 base = floor(p);
	vec3 a = fract(p);
	a = a*a*(3.0-2.0*a);
	vec2 grid = mod(base.xy,period) + a.xy;
	// Periods divide 256. Align the last voxel of each row explicitly.
	vec2 other = mod(base.xy+1.,period);
	vec2 shift = vec2(37.,113.) * base.z;
	vec2 s = (mod(base.xy,period)+shift+.5)/256.;
	vec2 n;
	if (other.x == 0. || other.y == 0.) {
		vec2 e = (other+shift+.5)/256.;
		n = mix(mix(textureLod(random_lattice,s,0.).rg,textureLod(random_lattice,vec2(e.x,s.y),0.).rg,a.x),
			mix(textureLod(random_lattice,vec2(s.x,e.y),0.).rg,textureLod(random_lattice,e,0.).rg,a.x),a.y);
	} else {
		n = textureLod(random_lattice,(grid+shift+.5)/256.,0.).rg;
	}
	return mix(n.x,n.y,a.z);
}

float cloud(vec3 pt, bool fine) {
	float belt = textureLod(currents,pt.xy,2.4).r;
	float base = field(pt*vec3(8.,8.,1.4)+vec3(4.,.6,6.),8.);
	float curl = field(pt*vec3(16.,16.,2.8),16.);
	float lobe = field(pt*vec3(32.,32.,4.7),32.);
	float h = abs(pt.z-.44);
	float mass = .22*belt+.345*base+.235*curl+.12*lobe+.04-.56*h*h;
	if (fine) {
		mass += .054*(field(pt*vec3(64.,64.,8.3),64.)-.5);
		mass += .026*(field(pt*vec3(128.,128.,12.5),128.)-.5);
		mass += .053*(textureLod(currents,pt.xy*5.+pt.z*.015,0.).g-.5);
	}
	return smoothstep(.552,.635,mass);
}

void fragment() {
	vec3 light = vec3(-.085,-.063,.68);
	float tr = 1.;
	float sun = 0.;
	float altitude = 0.;
	float jitter = textureLod(random_lattice,FRAGCOORD.xy/256.,0.).r;
	for (int i=0; i<28; i++) {
		float z = 1.-(float(i)+jitter*.35)/28.;
		vec3 sample_p = vec3(UV,z);
		float d = cloud(sample_p,true);
		if (d>.001) {
			float absorb = tr*(1.-exp(-.51*d));
			float optical = .84*cloud(sample_p+light*.101,true)
				+1.42*cloud(sample_p+light*.24,false)
				+2.42*cloud(sample_p+light*.5,false)
				+3.1*cloud(sample_p+light*.86,false);
			sun += absorb*exp(-optical);
			altitude += absorb*z;
			tr -= absorb;
			if (tr < .006) break;
		}
	}
	COLOR = vec4(1.-tr,sun,altitude,1.);
}
