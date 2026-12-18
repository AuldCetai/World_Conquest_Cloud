shader_type canvas_item;
render_mode unshaded;

uniform sampler2D painting : source_color, repeat_disable;
uniform sampler2D cutout : filter_linear_mipmap, repeat_disable;
uniform vec4 bounds;
// Waterline in art pixels, perspective scale, phase in radians.
uniform vec4 boat;
// Projected river tangent, perspective scale change and two bend coefficients.
uniform vec4 course;
// Draft in painted pixels and pitch relative to the river tangent.
uniform vec2 trim;
const float STROKES = 10.;

float stroke(vec2 p, vec2 a, vec2 b, float width, float aa) {
	vec2 segment = b-a;
	float f = clamp(dot(p-a,segment)/dot(segment,segment),0.,1.);
	return 1.-smoothstep(width-aa,width+aa,length(p-a-f*segment));
}

// A short pull and a slower recovery. Pitch the standing boatman's torso
// about his feet, keeping the oar in his hand through the stroke.
vec4 vessel(vec2 p, float t, float aa, float depth) {
	float effort = sin(t*STROKES+.29*sin(STROKES*t));
	// Level the mirrored painting. The pole pivots with the boatman's
	// hand while its blade still reaches the undisturbed water surface.
	p.y -= .042*p.x;
	vec2 hand = vec2(-51.+effort*2.35,-47.);
	hand.y += trim.x+trim.y*hand.x;
	vec2 tip = vec2(-109.+13.*effort,7.-max(0.,cos(STROKES*t))*12.);
	vec2 staff = hand-.38*(tip-hand);
	vec2 rod_at = p;
	p.y -= trim.x+trim.y*p.x;
	p.x -= effort*.078*clamp(-p.y-17.,0.,48.)*smoothstep(41.,49.,-p.x);
	vec2 src = vec2(1470.,753.)+vec2(-p.x,p.y);
	vec2 uv = (src-vec2(1376.,672.))/vec2(190.,86.);
	float m = texture(cutout,uv).r*(1.-smoothstep(-aa,aa,depth));
	vec3 ink = texture(painting,src/vec2(1672.,941.)).rgb;
	p = rod_at;
	float pole = stroke(p,staff,tip,.95,aa);
	float blade = stroke(p,mix(hand,tip,.84),tip,1.31,aa);
	float rim = stroke(p,staff-vec2(0.,.5),tip-vec2(0.,.5),.33,aa);
	vec3 wood = mix(vec3(.29,.176,.064),vec3(.82,.55,.24),.83*rim);
	float oar = max(pole,blade);
	return vec4(mix(ink,wood,oar),max(m,oar));
}

void fragment() {
	vec2 p = bounds.xy+UV*bounds.zw;
	vec2 world = boat.xy+p*boat.z;
	float t = boat.w;
	float aa = .64/boat.z;
	float close = smoothstep(0.19,.89,boat.z);
	float sunlight = 1.-smoothstep(0.,270.,abs(world.x-1170.));
	// Align the keel and its mirror about the river tangent, keeping the
	// poler and roof supports upright. Shorten the side view towards camera.
	p.y -= course.x*p.x;
	float perspective = 1.+course.y*p.x;
	float facing = inversesqrt(1.+pow(course.x/.40,2.));
	vec2 local = p / (perspective*vec2(facing,1.));
	// Use a foreshortened reflection broken up by the same river current.
	float row = .61*world.y+.031*world.x;
	float ripple = sin(row-12.*t) + .58*sin(2.42*row-18.*t+.048*world.x);
	// Let small wavelets cross the lower planks. The reflected hull begins
	// at that same moving edge, with more breakup farther from the boat.
	float edge = -.85+.34*sin(.19*local.x+9.*t)+.20*ripple;
	float depth = local.y-edge;
	float breakup = ripple*smoothstep(0.,11.,depth);
	vec2 mirrored = vec2(local.x+3.1*breakup,edge-max(0.,depth*1.35-2.7*breakup));
	vec4 reflected = vessel(mirrored,t,aa*1.4,-2.*aa);
	float wet = smoothstep(-aa,aa,depth)*(1.-smoothstep(25.,69.,p.y));
	// Reflections slip behind the near bank's tall seed heads.
	wet *= 1.-(1.-smoothstep(862.,985.,world.x))*smoothstep(671.,684.,world.y);
	float tint = reflected.a*wet*(.42+.13*ripple);
	float beam = 1.-smoothstep(53.,82.,abs(local.x));
	float contact = beam*(1.-smoothstep(0.,8.,abs(depth-1.)))*.68;
	vec3 water = mix(vec3(.115,.108,.056),reflected.rgb,tint/(tint+contact+.001));
	float opacity = max(contact,tint);
	// A narrow bow wave and two broken diverging lines, trailing upstream.
	float aft = max(0.,76.-p.x);
	float bend = (course.z+course.w*p.x)*p.x*p.x;
	float width = 1.+sqrt(aft)*.35+aft*.061;
	float y = p.y-bend-.6;
	float foam = sin(.139*p.x+13.*t+sin(.83*p.y))*.23 + .60 + .13*sin(.41*p.x+16.*t);
	// The wake dissipates in the bend, including after the stern has exited.
	float decay = smoothstep(-286.,-66.,p.x)*(1.-smoothstep(67.,84.,p.x));
	decay *= smoothstep(716.,924.,boat.x)*(1.-smoothstep(1750.,1895.,boat.x));
	float wake = min(abs(y-width+.89*ripple),abs(y+width*.62+1.23*ripple));
	float crests = 1.-smoothstep(.2,1.36+aa,wake);
	float trail = max(0.,1.-abs(y-width-3.+ripple*1.6)/(1.9+aa));
	// Water piles up at the bow and runs back in a broken, sunlit seam.
	float shoulder = smoothstep(10.,66.,local.x);
	float lip = 1.-smoothstep(.12,1.5+aa,abs(depth-.95-.47*ripple));
	float froth = (.80*crests+.35*trail)*decay*foam
		+ lip*beam*(.24+.65*shoulder)*foam*close;
	// A contact ring trails each push of the pole and opens into the current.
	float age = fract(STROKES*t/TAU-.20);
	float oar_x = -97.*facing/(1.+97.*facing*course.y);
	vec2 ring = (p-vec2(oar_x-91.*age,1.+bend))*vec2(1.,3.8);
	float arc = length(ring)-(2.+36.*sqrt(age));
	float splash = (1.-smoothstep(1.,3.+aa,abs(arc+.9*ripple))) *
		smoothstep(0.,.04,age)*(1.-smoothstep(.10,.82,age));
	froth = min(1.,froth+.73*splash*decay);
	opacity = froth+opacity*(1.-froth);
	water = mix(water,vec3(1.,.876,.63),froth/max(opacity,.001));
	vec4 hull = vessel(local,t,aa,depth);
	float glow = .18*sunlight + .28*(1.-close);
	hull.rgb = mix(hull.rgb,vec3(1.,.761,.439),glow);
	hull.rgb *= 1.-.24*beam*smoothstep(-3.5,0.,depth);
	float alpha = hull.a+opacity*(1.-hull.a);
	vec3 rgb = mix(water,hull.rgb,hull.a/max(alpha,.001));
	// The dark left bank hides the entrance, then the bow clears the bridge.
	float bank = smoothstep(648.,660.,world.x-.31*(world.y-650.));
	COLOR = vec4(rgb,alpha*bank);
}
