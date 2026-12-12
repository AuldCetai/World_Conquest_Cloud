shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
varying vec4 plot;
varying float opacity;

void vertex() {
	plot = INSTANCE_CUSTOM;
	opacity = COLOR.a;
}

void fragment() {
	vec2 extent = plot.zw;
	vec2 p = UV * extent;
	vec2 marks = texture(pattern, p / 12.0 + plot.xy).rg - .5;
	// Slight taper, stepped ends and an earth lip. Stagger the ditch on
	// neighbouring plots rather than stamping a regular field grid.
	p += marks * .087 + (UV.yx - .5) * (plot.xy - .5) * .37;
	vec2 edge = min(p, extent - p);
	float bank = min(edge.x, edge.y);
	float d = min(bank, (edge.x + edge.y - .09) * .7071);
	float pixel = max(.01, length(vec2(dFdx(p.x), dFdy(p.x))));
	float seed = plot.x;
	vec3 leaf = mix(vec3(.38,.435,.18), vec3(.775,.695,.38), seed);
	if (plot.y > .87) leaf = mix(vec3(.30,.39,.255), vec3(.51,.605,.47), seed);
	float rows = cos(p.y * 18.0 + .9 * marks.x);
	float light = marks.y*.30 + marks.x*.21 + .032 * rows * (1.0-smoothstep(.07,.14,pixel));
	vec3 rice = leaf + vec3(light,light,light*.8);
	vec3 clay = mix(vec3(.28,.295,.165), vec3(.60,.54,.34), smoothstep(.0,.08,d));
	clay += marks.x * .21;
	vec3 col = mix(clay, rice, smoothstep(.05,.13,d));
	col *= 1.0 - .13 * smoothstep(.06,.12,d) * (1.0 - smoothstep(.12,.19,d));
	COLOR = vec4(col, .68 * opacity * smoothstep(-.015,.042 + pixel*.50,d));
}
