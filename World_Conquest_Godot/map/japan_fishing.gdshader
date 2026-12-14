shader_type canvas_item;
render_mode unshaded;
uniform sampler2D waypoints : filter_nearest, repeat_disable;
uniform float preview_clock = -1.0;
uniform bool preview_fx = true;
varying vec2 local;
varying float swell;
varying float opacity;
varying float trail;
varying float moving;

vec2 route_point(int row, int x) {
	return texelFetch(waypoints,ivec2((x + 96) % 96,row),0).rg;
}

void vertex() {
	float encoded = floor(UV.y / 32.);
	int row = int(encoded) - 1;
	UV.y -= encoded * 32.;
	trail = step(1.5,UV.y);
	float kind = round(COLOR.b * 2.0);
	float phase = COLOR.g * TAU;
	float hour = (preview_clock < 0.0 ? TIME : preview_clock) / 3600.0;
	swell = TAU * 703.0 * hour + phase;
	float tide = TAU * 193.0 * hour + phase;
	float size = kind == 1.0 ? 0.66 : (kind == 2.0 ? 0.84 : 1.0);
	vec2 settings = vec2(0.);
	if (row >= 0 && preview_fx) settings = texelFetch(waypoints,ivec2(96,row),0).rg;
	moving = step(.5,settings.x);
	float turn = COLOR.r * TAU + 0.075 * sin(tide) + 0.018 * sin(swell);
	vec2 axis = vec2(cos(turn),sin(turn));
	vec2 drift = vec2(0.085 * sin(swell), 0.21 * cos(tide) + 0.04 * sin(swell));
	if (moving > .5) {
		float lap = fract(hour * settings.x + COLOR.g);
		// Irregular, smooth pacing around the fishing grounds. Delayed samples
		// leave a curved wake in the water as the bow rounds a turn.
		float progress = lap + .029 * sin(lap * TAU + phase) + .009 * sin(2. * lap * TAU);
		float lag = max(0.,(UV.y - 2.) / 16.);
		float point_no = 96. * fract(progress) - lag * settings.y;
		int idx = int(floor(point_no));
		vec2 a = route_point(row,idx);
		vec2 b = route_point(row,idx+1);
		vec2 before = route_point(row,idx-1);
		vec2 after = route_point(row,idx+2);
		vec2 dir = normalize(mix(b - before,after - a,fract(point_no)));
		VERTEX = mix(a,b,fract(point_no));
		axis = vec2(-dir.y,dir.x);
		drift = vec2(.021*sin(swell),.019*cos(tide));
		size *= 1.23;
	} else if (preview_fx) {
		size *= 1.13;
	}
	local = (UV - vec2(.5)) * vec2(2.0,3.6);
	if (trail > .5) {
		local = vec2(2.*UV.x-1.,(UV.y-2.) / 16.);
		VERTEX += axis * (local.x * size * (.66 + .66 * local.y)) * moving;
		UV = vec2(.5);
	} else {
		VERTEX += mat2(axis,vec2(-axis.y,axis.x)) * (local*size + drift);
		UV.x = (kind + UV.x) / 3.0;
	}
	opacity = COLOR.a;
}

void fragment() {
	if (trail > .5) {
		float back = local.y;
		float flutter = sin(45. * back - swell + 4.7 * local.x);
		float ripples = .5 + .5 * sin(64. * back - swell + flutter * 2.);
		float beam = .48 + .32 * back + .025 * flutter;
		float crest = abs(abs(local.x) - beam);
		float edge = 1. - smoothstep(.015,.065 + max(.04,fwidth(crest)),crest);
		float middle = 1. - smoothstep(.01,.38,abs(local.x) + .024*flutter);
		float foam = edge * (.19 + .18 * ripples) + middle * (.05 + .19 * ripples);
		foam *= smoothstep(.06,.32,back) * (1.-smoothstep(.42,.99,back));
		COLOR = vec4(.83,.97,.95,foam * opacity);
	} else {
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
}
