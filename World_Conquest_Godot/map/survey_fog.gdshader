shader_type canvas_item;
render_mode unshaded;
uniform sampler2D clouds : filter_linear_mipmap,repeat_enable;
varying vec2 world;
varying float fringe;
varying float edge_length;

void vertex() {
	world = VERTEX;
	fringe = COLOR.r < .5 ? 1. : 0.;
	edge_length = COLOR.g * 255.;
}

void fragment() {
	vec4 layer = texture(TEXTURE,UV);
	if (fringe > .5 || layer.a > .99) {
		// World-anchored cloud banks. Never sample the map underneath an
		// unknown land province, even at the edge of a newly surveyed area.
		vec2 wind = texture(clouds,world/347.).rg - .5;
		vec2 curl = texture(clouds,world/73.+.19*wind).rg - .5;
		float grain = texture(clouds,world/15.+.12*curl).g - .5;
		float mist = smoothstep(-.35,.46,.74*wind.g+.59*curl.r+.16*grain);
		vec3 ink = mix(vec3(.047,.079,.104),vec3(.134,.188,.213),mist);
		float opacity = 1.;
		if (fringe > .5) {
			float d = length(vec2(max(0.,abs(UV.x)-edge_length),UV.y));
			opacity = 1. - smoothstep(.60,10.+3.*curl.g+4.*wind.x+1.6*grain,d);
		}
		layer=vec4(ink,opacity);
	}
	COLOR=layer;
}
