shader_type canvas_item;
render_mode unshaded;

// Within the fixed patch a breeze carries the exhaust right and up. Market
// walkers use the same batch, but follow the short axis of a town street.
varying vec2 trait;
void vertex() {
	trait = INSTANCE_CUSTOM.rg;
}

void fragment() {
	vec2 p = UV - .5;
	float t = TIME * (TAU / 3600.);
	float phase = trait.y;
	vec4 result;
	if (trait.x < .5) {
		float clouds = 0.;
		for (int i=0; i<3; i++) {
			float life = fract(t * (690. / TAU) + phase + float(i)/3.);
			vec2 drift = vec2(.31*life+.048*life*sin(t*611.+phase*TAU),-.30*life);
			vec2 q = (p-drift)/(.048+.164*life);
			clouds += (1.-smoothstep(.05,1.,dot(q,q))) * sin(PI*life) * .32;
		}
		result = vec4(.93,.91,.80,clouds);
	} else {
		float a = t*354.+phase*TAU;
		vec2 q = p - vec2(.026*sin(a*8.),.318*sin(a));
		float edge = max(.013, fwidth(q.x)*.50);
		vec3 coat = mix(vec3(.26,.36,.45),vec3(.76,.33,.15),step(.5,phase));
		float disk = 1.-smoothstep(.063-edge,.063+edge,length(q));
		float shade = 1.-smoothstep(.08-edge,.08+edge,length(q-vec2(.02,.02)));
		float hat = 1.-smoothstep(.04-edge,.04+edge,length(q+vec2(.007)));
		result = vec4(mix(mix(vec3(.16,.116,.085),coat,disk),vec3(.92,.77,.50),hat),max(disk,shade*.55));
	}
	COLOR = result*COLOR;
}
