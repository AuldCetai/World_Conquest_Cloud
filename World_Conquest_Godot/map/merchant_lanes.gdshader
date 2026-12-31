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
varying float laden;
void vertex() {
	location = VERTEX;
	float open = texelFetch(available,ivec2(int(round(COLOR.b*255.)),1),0).r;
	float seen = texelFetch(available,ivec2(int(round(COLOR.g*sea_divisor)),0),0).r;
	laden = step(.85,open);
	strength = COLOR.r*step(.5,open)*seen;
}
void fragment() {
	float hour = motion_enabled ? (clock_override < 0. ? TIME : clock_override)/3600. : 0.;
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
		float gold = mix(.36,.93,laden)*border + mix(.22,.74,laden)*running + .065*band;
		float fill = band*(mix(.24,.54,laden)+.14*pearl);
		opacity = fill+gold*(1.-fill);
		vec3 edge = mix(vec3(.68,.94,.92),vec3(1.,.82,.38),laden);
		tint = mix(vec3(.064,.51,.61),edge,gold/max(.001,opacity));
	}
	COLOR = vec4(tint,opacity*strength);
}
