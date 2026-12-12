shader_type canvas_item;
render_mode unshaded;

// The packed relief atlas stores local normal XY, leaf density and silhouette.
// Every tree is rotated independently. Keep the sunlight and shade map-fixed.
varying vec2 canopy;
varying vec2 sun_local;
varying vec3 pigment;
varying vec4 tint;
const vec2 SUN=vec2(-.60,-.80);

void vertex() {
	float cell=floor(INSTANCE_CUSTOM.r+.5);
	vec2 axis=INSTANCE_CUSTOM.gb;
	vec2 other=vec2(-axis.y,axis.x);
	vec2 p=(UV-.5)*vec2(2.,-2.);
	canopy=axis*p.x+other*p.y;
	sun_local=vec2(dot(SUN,axis),-dot(SUN,other));
	UV=(UV+vec2(mod(cell,4.),floor(cell/4.)))*.25;
	// Broadleaf, cedar, maple and pine, with small variations between stands.
	vec3 crown = cell<4. ? vec3(.34,.485,.18) :
		cell<8. ? vec3(.18,.37,.22) :
		cell<12. ? vec3(.47,.52,.195) : vec3(.215,.405,.245);
	float warm=.5+.5*sin(cell*1.76+axis.y*1.4);
	pigment=crown+vec3(.048,.019,-.012)*(warm-.4);
	tint=COLOR;
	// Tone down the warm riverside tints in the sun, keeping the red maples.
	tint.rgb=min(tint.rgb,vec3(1.48,1.19,1.12));
}

void fragment() {
	vec4 leaf=texture(TEXTURE,UV);
	vec2 normal=leaf.rg*2.-1.;
	float sun=dot(normal,sun_local);
	float lit=clamp(.055+leaf.b*.77+sun*.38+dot(canopy,SUN)*.27,0.,1.);
	vec3 deep=vec3(.07,.135,.062);
	vec3 rgb=mix(deep,pigment,smoothstep(.02,.85,lit));
	rgb+=vec3(.20,.163,.076)*smoothstep(.59,1.,lit);
	// A second, displaced silhouette keeps shadow inside each reserved quad.
	float cast=texture(TEXTURE,UV+sun_local*.015).a*(1.-smoothstep(.82,1.,length(canopy)));
	float ground=1.-smoothstep(.34,.84,length(canopy+.14*SUN));
	float shade=cast*.47+ground*.23;
	float alpha=leaf.a+(1.-leaf.a)*shade;
	vec3 composite=mix(vec3(.067,.080,.039),rgb,leaf.a/max(.0001,alpha));
	COLOR=vec4(composite,alpha)*tint;
}
