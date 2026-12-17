shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : filter_linear_mipmap, repeat_enable;
varying vec4 plot;
varying float opacity;
uniform vec4 camera_view = vec4(0.,0.,1.,0.);
varying vec2 field_pos;

void vertex() {
	plot = INSTANCE_CUSTOM;
	// Margin for the field banks. No extra quad or extra draw call.
	vec2 scale = 1.0 + vec2(.65) / plot.zw;
	VERTEX *= scale;
	field_pos = ((MODEL_MATRIX*vec4(VERTEX,0.,1.)).xy - camera_view.xy)/camera_view.z;
	UV = (UV-.5)*scale+.5;
	opacity = COLOR.a;
}

void fragment() {
	vec2 extent = plot.zw;
	vec2 p = UV * extent;
	vec2 marks = texture(pattern, p / 14.0 + plot.xy).rg - .5;
	vec2 straw = texture(pattern, p / vec2(5.8,3.8) - plot.xy).rg - .5;
	// Slight taper, stepped ends and an earth lip. Stagger the ditch on
	// neighbouring plots rather than stamping a regular field grid.
	p += marks * .12 + (UV.yx - .5) * (plot.xy - .5) * .56;
	p.y += sin(UV.x * 4.0 + plot.x * 6.28) * .045 + straw.y*.033;
	p.x += straw.x*.072;
	vec2 edge = min(p, extent - p);
	float bank = min(edge.x, edge.y);
	float d = min(bank, (edge.x + edge.y - .15) * .7071);
	float pixel = max(.01, length(vec2(dFdx(p.x), dFdy(p.x))));
	float seed = plot.x;
	vec3 leaf = mix(vec3(.34,.47,.147), vec3(.86,.724,.326), seed);
	bool flooded = plot.y > .79;
	if (flooded) leaf = mix(vec3(.227,.403,.329), vec3(.54,.69,.604), seed);
	float rows = cos(p.y * (20.0+4.0*seed) + 1.1 * marks.x + .43 * straw.g);
	float light = marks.y*.28 + marks.x*.21 + straw.y*.16 + straw.r*.10;
	light += (.037 + .027*seed) * rows * (1.0-smoothstep(.065,.14,pixel));
	if (flooded) light += .12*smoothstep(.22,.38,straw.x+.32*marks.x);
	if(camera_view.w>7.){
		// Same wind front and hourly period as japan_canopy.
		float phase=TIME*(TAU/3600.);
		float front=dot(field_pos,vec2(.48,-.17))-1110.*phase;
		float bend=front+.78*sin(field_pos.y*.48-269.*phase);
		float gust=smoothstep(.04,.97,sin(bend));
		float gleam=sin(bend*5.2+.65*straw.r+.64*marks.y);
		float glitter=smoothstep(.45,1.05,gleam+.94*straw.r);
		light+=smoothstep(7.,14.,camera_view.w)*gust*(flooded ? .15*glitter : .037+.033*gleam);
	}
	vec3 rice = leaf + vec3(light,light,light*.8);
	vec3 clay = mix(vec3(.28,.295,.165), vec3(.60,.54,.34), smoothstep(.0,.08,d));
	clay += marks.x * .21;
	// Planted embankments vary with moisture and break up the parcel outline.
	float verge = smoothstep(.12,.32,straw.r + marks.x*.8) * (1.-smoothstep(.06,.27,d));
	vec3 col = mix(clay, rice, smoothstep(.06,.15,d));
	// A thin sun-facing lip and the damp inner edge of the levee.
	float rim = smoothstep(.005,.042,d)*(1.-smoothstep(.052,.085,d));
	col += vec3(.16,.135,.073)*rim*(.78+.22*marks.x)*(1.-smoothstep(.069,.15,pixel));
	col = mix(col, vec3(.28,.35,.13), verge*.66);
	col *= 1.0 - .13 * smoothstep(.06,.12,d) * (1.0 - smoothstep(.12,.19,d));
	float stand = smoothstep(-.025,.07+pixel*.35,d);
	float apron = smoothstep(-.31,-.025,d + .21*marks.g + .13*straw.g);
	vec3 moss = vec3(.34,.38,.165) + .13*marks.g + .12*straw.r;
	col = mix(moss,col,stand);
	COLOR = vec4(col, opacity * mix(.48*apron,.79+.13*straw.r,stand));
}
