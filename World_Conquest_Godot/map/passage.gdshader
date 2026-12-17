shader_type canvas_item;
render_mode unshaded;
uniform float local_time;
uniform bool shadow_pass;
uniform sampler2D crane_wings : source_color, filter_linear_mipmap;
varying float crane;
varying float shade;

// Local x is the direction of flight. Each wrist trails the elbow through
// the downstroke. Primaries fold back in recovery and stretch out to glide.
void vertex(){
	float seed = INSTANCE_CUSTOM.r * TAU;
	crane = 1.-INSTANCE_CUSTOM.a;
	float t = local_time;
	float bend = smoothstep(-.40, .52, sin(t * 1.42 + seed*1.6) + .36*sin(t*2.35+seed));
	float beat = t * (10.4 + 2.5*INSTANCE_CUSTOM.g) * (1.-.39*crane) + seed;
	float span = abs(VERTEX.y);
	float wing = smoothstep(.055,.20,span);
	float elbow = min(.43,span);
	float wrist = max(0.,span-.43);
	float stroke = sin(beat);
	float tip = sin(beat-.87);
	float fold = .5+.5*tip;
	float roll = sin(t*1.92+seed)*.10 + INSTANCE_CUSTOM.b*.42 - .21;
	float sd = sign(VERTEX.y);
	float root_scale = 1.0-bend*.31*stroke*stroke;
	float tip_scale = 1.0-bend*(.45*tip*tip+.19*fold);
	VERTEX.y = mix(VERTEX.y,sd*(elbow*root_scale+wrist*tip_scale)*(1.0+sd*roll*.35-abs(roll)*.2),wing);
	VERTEX.x += bend*wing*(.042*stroke - .42*fold*wrist) - wrist*roll*sd*.34;
	VERTEX.x -= wing*.017*cos(t*2.2+seed);
	shade = 1.0 + wing*(bend*(-.20*stroke - .11*tip) + roll*sd);
}

void fragment(){
	if(shadow_pass){
		float mask = crane>.5 ? textureLod(crane_wings,UV,3.8).a : textureLod(TEXTURE,UV,3.8).a;
		COLOR = vec4(.055,.114,.146,mask*COLOR.a*.29);
	} else {
		vec4 ink = crane>.5 ? texture(crane_wings,UV) : texture(TEXTURE,UV);
		COLOR = vec4(ink.rgb*shade,ink.a*COLOR.a);
	}
}
