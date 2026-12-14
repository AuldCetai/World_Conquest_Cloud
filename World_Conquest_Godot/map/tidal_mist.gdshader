shader_type canvas_item;
render_mode unshaded;
uniform sampler2D drift : repeat_enable, filter_linear_mipmap;
uniform float local_time;
uniform float density;
uniform float light_strength;
varying vec2 world_point;
void vertex(){ world_point=VERTEX; }

void fragment(){
	// Stretched bands slip along the valley, with slightly different wind
	// at the two heights. Coordinates are map-fixed even when the camera pans.
	float t = local_time;
	vec2 wind = vec2(.933, -.36);
	vec2 at = world_point - vec2(.91,-.20)*t;
	vec2 p = vec2(dot(at,wind),dot(at,vec2(-wind.y,wind.x)));
	vec2 drift_uv = p/vec2(292.,188.);
	vec2 mass=texture(drift,drift_uv).rg-.5;
	float sun = smoothstep(-.15,.29,mass.r-.38*mass.y);
	// Small, high clouds drift independently of the occasional valley fog.
	// Their penumbra runs underneath, leaving roads and towns legible.
	vec2 cloud_at = (world_point - vec2(1.38,-.31)*t)/vec2(167.,95.);
	vec2 billow = texture(drift, cloud_at + mass*.061).rg-.5;
	vec2 curl = texture(drift, cloud_at*2.7 + billow*.1 - vec2(t*.0016,0.)).rg-.5;
	float tuft = .69*billow.r+.38*mass.g+.28*curl.g+.09*curl.x;
	float cloud = smoothstep(.032,.311,tuft);
	float shade = (.008+.084*sun+.026*smoothstep(.04,.31,billow.y))*light_strength;
	float haze = light_strength*cloud*(.10+.022*curl.r);
	vec3 pearl = vec3(.925,.947,.917);
	if(density>.001){
		vec2 shift=mass*vec2(9.,6.) + vec2(.33,-.105)*t;
		vec2 eddy=texture(drift,(p+shift)/vec2(84.,51.)).rg-.5;
		vec2 wide=texture(drift,(p+6.*eddy+shift*.2)/vec2(189.,55.)).gb-.5;
		vec2 curl=texture(drift,(p+3.1*eddy+vec2(-.37,.024)*t)/vec2(43.,20.)).rg-.5;
		float ribbon = .53*wide.x + .21*wide.y + .46*mass.g + .29*eddy.y + .14*curl.x;
		float banks = smoothstep(-.18,.32,ribbon);
		float wisp = smoothstep(-.03,.30,.62*wide.x+.36*eddy.x+.20*curl.y+.12*mass.x);
		haze += density * (.012 + .15*banks + .058*wisp)*(1.-cloud*.31);
		pearl = mix(vec3(.678,.828,.86),vec3(1.,.959,.850),clamp(.65-sun*.54+wide.y*.8+eddy.x*.33,0.,1.));
	}
	float a = haze+shade*(1.-haze);
	vec3 rgb = pearl*haze + vec3(.044,.094,.156)*shade*(1.-haze);
	COLOR=vec4(rgb/max(.0001,a),a);
}
