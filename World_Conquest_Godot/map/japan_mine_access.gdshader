shader_type canvas_item;
render_mode unshaded;

// Narrow dirt lanes use the same warm earth as the intercity roads.
// UV.x spans the shoulders. UV.y is distance in map units, not screen pixels.
varying vec2 world_point;
varying vec4 tint;

float noise_at(vec2 p) {
	return fract(sin(dot(p,vec2(127.1,311.7))) * 43758.5453);
}

float soil(vec2 p) {
	vec2 cell = floor(p);
	vec2 t = smoothstep(vec2(0.), vec2(1.),fract(p));
	return mix(mix(noise_at(cell),noise_at(cell+vec2(1.,0.)),t.x),
		mix(noise_at(cell+vec2(0.,1.)),noise_at(cell+vec2(1.)),t.x), t.y);
}

void vertex() {
	world_point = VERTEX;
	tint = COLOR;
}

void fragment() {
	float edge = abs(UV.x);
	float pixel = max(.01,length(vec2(dFdx(UV.x),dFdy(UV.x))));
	float detail = 1. - smoothstep(.34,.83,pixel);
	float grain = mix(.5,soil(world_point*5.7),detail);
	float dirt = soil(world_point*.83);
	float wind = .09*(dirt-.5);
	float rut = abs(abs(UV.x+wind)-.40);
	float tracks = detail*(1. - smoothstep(.025,.12+.5*pixel,rut));
	float shoulder = smoothstep(.50,.96,edge+.11*(grain-.5));
	vec3 worn = mix(vec3(.64,.55,.397),vec3(.79,.682,.477),dirt);
	worn *= (1.01+.155*(grain-.5)-.185*tracks);
	vec3 clay = mix(worn,vec3(.32,.23,.145),shoulder*.78);
	float fade = max(.1,pixel*.57);
	float alpha = 1.-smoothstep(.68-.36*fade+.09*(grain-.5),1.+.42*fade,edge);
	COLOR=vec4(clay,alpha*(.93-.21*shoulder))*tint;
}
