shader_type canvas_item;
render_mode unshaded;

// A slow wind front passes from grove to grove. Keep the centre of each
// rosette fixed while the outer palm fronds flutter in the gusts.
varying vec4 tint;
varying vec2 tile;
varying vec2 sway;

void vertex() {
	float species = floor(INSTANCE_CUSTOM.r + .5);
	tile = vec2(mod(species,4.),floor(species/4.));
	float t = TIME * (TAU / 3600.);
	float phase = INSTANCE_CUSTOM.g;
	float gust = sin(784.*t+phase) + .36*sin(1511.*t+phase*.5 + 2.*INSTANCE_CUSTOM.b);
	float turn = INSTANCE_CUSTOM.b + .31;
	sway = vec2(cos(turn),sin(turn)) * gust * (species < 4. ? .054 : .023);
	tint = COLOR;
	tint.rgb *= (.88 + .07*cos(phase*4.3) + .045*gust);
}

void fragment() {
	vec2 rel = UV - .5;
	vec2 leaf = UV - sway * (3.4*dot(rel,rel));
	vec2 coord = (tile + clamp(leaf,vec2(.016),vec2(.984))) / vec2(4.,3.);
	COLOR = texture(TEXTURE,coord)*tint;
}
