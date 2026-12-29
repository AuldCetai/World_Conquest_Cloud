shader_type canvas_item;
render_mode unshaded;
uniform bool motion = true;
uniform float zoom = 1.;
varying vec4 kind;
varying vec2 where;
varying vec2 axis;
varying vec4 tint;

void vertex() {
	kind = INSTANCE_CUSTOM;
	float phase = TAU*kind.z;
	vec2 cc = vec2(cos(phase),sin(phase));
	axis = cc;
	where = VERTEX;
	VERTEX = mat2(cc,vec2(-cc.y,cc.x))*VERTEX*kind.x;
	tint = COLOR;
	if (motion && kind.y < 2.5) {
		float beat = TAU*(TIME/3600.);
		float wind = .022*sin(beat*596.+phase)+.013*sin(beat*283.+phase*2.);
		VERTEX.x += wind*kind.x*(1.-.53*where.y);
	}
}

void fragment() {
	vec2 light = vec2(-.60,-.80);
	vec2 local_sun = vec2(dot(light,axis),dot(light,vec2(-axis.y,axis.x)));
	vec2 u = where;
	float d = length(u);
	float aa = clamp(1./(kind.x*zoom),.015,.29);
	// Leave a soft margin inside the rotated quad, even on the lee side.
	float shade = .52*(1.-smoothstep(.31,.785,length(u+.207*local_sun)));
	float opacity;
	vec3 albedo;
	float variety = fract(16.37*kind.z);
	if (kind.y < 1.5) {
		// The same canopy relief used in Japan, relit after rotating each tree.
		float cell = floor(4.*variety) + kind.y*4. + (kind.z>.46 ? 8. : 0.);
		vec2 uv = (UV+vec2(mod(cell,4.),floor(cell/4.)))*.25;
		// Avoid sampling adjacent crowns from a coarse atlas mip.
		float level = max(0.,log2(float(textureSize(TEXTURE,0).x)*.125*aa));
		vec4 relief = textureLod(TEXTURE,uv,level);
		vec2 normal = relief.rg*2.-1.;
		float sun = dot(normal,local_sun*vec2(1.,-1.));
		float lit = .156+.71*relief.b+.34*sun+.24*dot(u,local_sun);
		vec3 pigment = mix(vec3(.43,.534,.183),vec3(.22,.422,.192),kind.w);
		pigment = mix(pigment,vec3(.227,.37,.217),kind.y*.70);
		pigment += vec3(.103,.078,.017)*(variety-.45);
		albedo = mix(vec3(.058,.136,.083),pigment,smoothstep(.04,.82,lit));
		albedo += vec3(.17,.142,.054)*smoothstep(.62,1.,lit);
		opacity = relief.a*(1.-smoothstep(.77,1.,d));
	} else if (kind.y < 2.5) {
		// Curved palmate fronds with a light rachis and serrated margin.
		float angle = atan(u.y,u.x+.00001);
		float count = 7.+floor(4.*variety);
		float phase = TAU*kind.z;
		float curl = d*(.27*sin(phase*3.)+.19*cos(2.*angle-phase));
		float sweep = angle*count/TAU + curl + .117*sin(3.*angle+1.6*d+phase);
		float arm = TAU*floor(sweep+.5)/count;
		float lateral = fract(sweep+.5)-.5;
		float mid = abs(lateral);
		float len = .696+.133*cos(arm*3.+variety*5.)+.087*sin(arm*5.+phase);
		float radius = d/len;
		float flute = cos(39.*radius+mid*4.2+phase)*smoothstep(7.,23.,kind.x*zoom);
		float margin = (.484-.175*radius+.065*flute)*(1.-smoothstep(.58,1.,radius));
		float spread = min(.24,aa*count/(TAU*max(d,.31))*.54);
		opacity = (1.-smoothstep(margin-spread,margin+spread,mid))*(1.-smoothstep(.876-aa,1.+aa,radius));
		opacity = max(opacity,1.-smoothstep(.17,.335,d));
		vec2 facing = vec2(cos(arm),sin(arm));
		float facet = dot(local_sun,vec2(-facing.y,facing.x));
		float fold = clamp(lateral*8.,-1.,1.)*facet;
		float sun = .52+.25*dot(local_sun,facing)+.175*fold-.34*mid+.069*flute;
		sun += .093*cos(arm*4.+phase)+.16*(1.-smoothstep(.16,.42,d));
		sun *= .85+.15*smoothstep(.04,.31,d);
		albedo = mix(vec3(.045,.157,.082),vec3(.434,.581,.238),clamp(sun,0.,1.));
		albedo += vec3(.083,.068,.018)*(1.-smoothstep(.015,.056+spread,mid));
		albedo *= .90+.19*variety;
		shade *= .88;
	} else {
		// Eroded coastal blocks, flat on the lee side.
		vec2 q = u * vec2(.93,1.08+variety*.43);
		float angle = atan(q.y,q.x+.00001);
		float grain = .055*cos(angle*3.+variety*3.)+.029*sin(angle*7.+kind.z*4.);
		float r = length(q)+grain;
		float face = dot(q,local_sun) + grain*1.4;
		float ao = smoothstep(.47,.67,r);
		float seam = abs(q.y+.31*q.x+.056*sin(q.x*13.+kind.z*TAU));
		float groove = (1.-smoothstep(.006,.036+aa*.39,seam)) * smoothstep(5.,12.,kind.x*zoom);
		float value = .28+.196*smoothstep(-.075,.155,face)+.085*variety-.15*ao-.066*groove;
		albedo = vec3(1.,.884,.714)*value;
		opacity = .92*(1.-smoothstep(.482-aa*.49,.643+aa*.49,r));
		shade *= .56;
	}
	float a = opacity+(1.-opacity)*shade;
	COLOR = vec4(mix(vec3(.054,.083,.045),albedo,opacity/max(.0001,a)),a)*tint;
}
