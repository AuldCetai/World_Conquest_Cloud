shader_type canvas_item;
uniform float sea_divisor=255.;
render_mode unshaded;
uniform sampler2D available : filter_nearest, repeat_disable;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
uniform float view_zoom = 1.;
uniform float chart = 0.;
uniform bool motion_enabled = true;
uniform float clock_override = -1.;
varying vec2 location;
varying float strength;
void vertex() {
	location = VERTEX;
	float open = texelFetch(available,ivec2(int(round(COLOR.b*255.)),1),0).r;
	float seen = texelFetch(available,ivec2(int(round(COLOR.g*sea_divisor)),0),0).r;
	strength = COLOR.r*open*seen;
}
void fragment() {
	float hour = (clock_override < 0. ? (motion_enabled ? TIME : 0.) : clock_override)/3600.;
	float near = smoothstep(.5,4.,view_zoom);
	vec2 ripple = texture(pattern, location/66. - vec2(5.,-2.)*hour).rg-.5;
	float d = abs(UV.y + (.16-.16*chart)*ripple.g);
	float width = max(.018, fwidth(UV.y));
	float band = 1.-smoothstep(.25,1.,d);
	float fairway = 1.-smoothstep(.0,.44,abs(d-.34));
	float t = UV.x - 12600.*hour*sign(UV.y);
	float foam = texture(pattern,vec2(t/63.,UV.y*1.6)+ripple*.125).g;
	float pearl = smoothstep(.55,.88,foam)*fairway;
	vec3 tint = mix(vec3(.20,.69,.74),vec3(.70,.96,.93),pearl);
	float opacity = band*(.14+.09*ripple.r+.062*fairway+.14*pearl)*mix(1.,.30,near);
	if (chart>.5) {
		// In the nautical chart, use an ink wash and a fine gold edge.
		// The intermittent shining streaks travel with each stream of ships.
		float rim = abs(d-.77);
		float stroke = clamp(1.05*width,.004,.046);
		float border = (1.-smoothstep(.0,stroke+width,rim))*min(1.,.18/width);
		float dash = smoothstep(.44,.99,.5+.5*cos(t*TAU/79.));
		float running = (1.-smoothstep(.0,.028+width,abs(d-.32+.05*ripple.g)))*dash;
		float gold = .78*border + .36*running + .09*band;
		float fill = band*(.36+.14*pearl);
		opacity = fill+gold*(1.-fill);
		tint = mix(vec3(.073,.60,.67),vec3(1.,.83,.47),gold/max(.001,opacity));
	}
	COLOR = vec4(tint,opacity*strength);
}
