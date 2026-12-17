shader_type canvas_item;
render_mode unshaded;

// Shared low-frequency draft. Each reed plume and broadleaf crown responds
// slightly differently; shading, trunk and contact shadows remain anchored.
varying vec2 tile;
varying vec2 gust;
varying vec4 tint;

void vertex() {
	float t = TIME * (TAU/3600.);
	float cell = floor(INSTANCE_CUSTOM.r+.5);
	tile = vec2(mod(cell,4.),floor(cell/4.));
	float phase = INSTANCE_CUSTOM.g;
	float wind = sin(phase-912.*t)+.38*sin(phase*.5-1771.*t);
	float ripple = sin(INSTANCE_CUSTOM.b+2450.*t);
	float bend = cell>=12. ? .045 : (cell>=4. && cell<8. ? .013 : .022);
	gust = vec2(1.,-.28)*bend*(wind+.32*ripple);
	tint = COLOR;
	tint.rgb *= INSTANCE_CUSTOM.a*(1.+.034*wind+.016*ripple);
}

void fragment() {
	vec2 leaf = vec2(UV.x,1.-UV.y);
	vec2 d = leaf-.5;
	float edge = dot(d,d);
	leaf -= gust*(.24+2.7*edge)*(1.-smoothstep(.15,.239,edge));
	COLOR = tint*texture(TEXTURE,(tile+clamp(leaf,vec2(.01),vec2(.99)))*.25);
}
