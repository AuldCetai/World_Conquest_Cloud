shader_type canvas_item;
render_mode unshaded;
varying vec2 local;
varying float swell;
varying float opacity;

void vertex() {
	float kind = round(COLOR.b * 2.0);
	float phase = COLOR.g * TAU;
	float hour = TIME / 3600.0;
	swell = TAU * 703.0 * hour + phase;
	float tide = TAU * 193.0 * hour + phase;
	float turn = COLOR.r * TAU + 0.075 * sin(tide) + 0.018 * sin(swell);
	vec2 axis = vec2(cos(turn),sin(turn));
	float size = kind == 1.0 ? 0.66 : (kind == 2.0 ? 0.84 : 1.0);
	local = (UV - vec2(.5)) * vec2(2.0,3.6);
	// Even the longest hull and its foam stay inside the 2.5 unit survey disk.
	vec2 drift = vec2(0.085 * sin(swell), 0.21 * cos(tide) + 0.04 * sin(swell));
	VERTEX += mat2(axis,vec2(-axis.y,axis.x)) * (local*size + drift);
	UV.x = (kind + UV.x) / 3.0;
	opacity = COLOR.a;
}

void fragment() {
	vec4 boat = texture(TEXTURE, UV);
	// Two fine broken crests wash down the sides of each fishing boat.
	float depth = clamp(local.y + .96,0.,2.8);
	float wave = swell - 6.0 * depth + local.x * 2.2;
	float beam = .03 + .38 * sqrt(depth) + .022 * sin(wave);
	float gap = abs(abs(local.x) - beam);
	float aa = max(.035, fwidth(gap));
	float ridge = (1. - smoothstep(.016,.016 + aa,gap)) * min(1.,.07/aa);
	float fade = smoothstep(-1.06,-.70, local.y) * (1.-smoothstep(.3,1.67,local.y));
	float foam = ridge * fade * (.34 + .17*sin(wave));
	float alpha = boat.a + (1.-boat.a)*foam;
	vec3 pigment = mix(vec3(.86,.99,.96),boat.rgb,boat.a / max(alpha,.0001));
	COLOR = vec4(pigment, alpha * opacity);
}
