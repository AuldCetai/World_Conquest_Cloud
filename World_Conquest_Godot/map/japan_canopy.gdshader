shader_type canvas_item;
render_mode unshaded;

// The packed relief atlas stores local normal XY, leaf density and silhouette.
// Every tree is rotated independently. Keep the sunlight and shade map-fixed.
varying vec2 canopy;
varying vec2 sun_local;
varying vec3 pigment;
varying vec4 tint;
const vec2 SUN=vec2(-.60,-.80);
// xy = offset, z = physical scale, w = appearance scale (zero in classic mode).
uniform vec4 camera_view = vec4(0.,0.,1.,0.);
uniform vec3 groves[9];
varying float bloom;
varying float ivory;
varying float woodland;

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
	bloom=0.;
	ivory=0.;
	woodland=0.;
	if (camera_view.w > 5.5) {
		// Integral cycles per hour keep the breeze continuous at TIME rollover.
		float phase = TIME * (TAU / 3600.);
		vec2 stand = (MODEL_MATRIX[3].xy - camera_view.xy)/camera_view.z;
		// Adjacent trees share a cool, sheltered or sun-warmed palette. Use
		// stable map coordinates, so a grove never changes as the camera pans.
		if(INSTANCE_CUSTOM.a>=0.) {
			woodland = smoothstep(5.5,10.,camera_view.w);
			VERTEX *= 1.+woodland*INSTANCE_CUSTOM.a;
			// On the river banks, keep the warm maple clusters but soften
			// the former amber tint to match the surrounding mixed woodland.
			tint.rgb=mix(tint.rgb,vec3(1.),.29*woodland);
			// Recover a little of the transparent border in the profile atlas.
			UV -= (p*vec2(.125,-.125))*(.063*woodland);
			float hill=sin(dot(stand,vec2(.194,.227))+1.2*sin(stand.y*.347));
			float wood=.5+.3*hill+.2*sin(dot(stand,vec2(-.42,.51))+hill);
			vec3 grove=mix(vec3(.156,.371,.224),vec3(.415,.553,.202),wood);
			vec3 species=cell<4. ? vec3(.34,.522,.182) :
				cell<8. ? vec3(.165,.405,.237) :
				cell<12. ? vec3(.514,.581,.219) : vec3(.211,.43,.229);
			pigment=mix(pigment,mix(species,grove,.39)+vec3(.045,.018,-.012)*(warm-.4),woodland);
		}
		// Existing tree positions supply the irregular edges. A few dark
		// evergreens punctuate the pink and ivory deciduous canopies.
		for(int i=0;i<9;i++){
			vec3 grove=groves[i];
			vec2 d=stand-grove.xy;
			if(max(abs(d.x),abs(d.y))>grove.z*1.35) continue;
			float spread=length(vec2(d.x,(d.y+.36*d.x)/.71))/max(.01,grove.z);
			float variation=.15*sin(dot(d,vec2(.61,.78)))+.13*sin(dot(d,vec2(-.36,1.07)))+.1*cos(dot(d,vec2(.49,.91)));
			float soil=1.-spread+variation+.11*sin(atan(axis.y,axis.x)*2.7+cell*2.815);
			float density=smoothstep(.03,.34,soil);
			if(cell>=12. && axis.y<.24) density*=.08;
			bloom=max(bloom,density);
		}
		if(bloom>.002){
			// A flowering cedar silhouette would look like a pink star.
			// For dense blossoms use its broadleaf neighbour in the same
			// atlas column. Retain the evergreen accents and edge trees.
			if (INSTANCE_CUSTOM.a>=0. && bloom>.42 && mod(floor(cell/4.),2.)>.5) UV.y -= .25;
			ivory=clamp(.43+.31*sin(dot(stand,vec2(.61,.34)))+.23*axis.x+.14*sin(cell*4.),0.,1.);
			tint.rgb=mix(tint.rgb,vec3(1.),bloom*.84);
		}
		if(camera_view.w > 7.){
			float travel = dot(stand,vec2(.48,-.17)) - 1110.*phase;
			float gust = smoothstep(.1,.98,sin(travel+.78*sin(stand.y*.48-269.*phase)));
			float tremble = sin(2578.*phase + cell*3.86+axis.y*6.);
			float pulse = (gust+.22)*smoothstep(7.,15.,camera_view.w);
			sun_local += vec2(.15,-.09)*pulse*(1.+.45*tremble);
			// The perimeter and the trunk stay seated while the upper leaves shift.
			if (INSTANCE_CUSTOM.a<0.) canopy -= vec2(.045,-.013)*pulse;
			// Gusts move the tips by a fraction of a leaf cluster. The tree
			// transform, clearance and contact shadow stay fixed.
			UV += vec2(axis.x,-other.x)*(.0043*woodland*pulse*(.66+.34*tremble));
			tint.rgb *= 1.+.098*pulse*(.65+.35*tremble);
		}
	}
}

void fragment() {
	vec4 leaf=texture(TEXTURE,UV);
	vec2 normal=leaf.rg*2.-1.;
	float sun=dot(normal,sun_local);
	float lit=clamp(.055+leaf.b*.77+sun*.38+dot(canopy,SUN)*.27,0.,1.);
	vec3 deep=mix(vec3(.07,.135,.062),vec3(.109,.192,.095),woodland);
	lit=mix(lit,.116+lit*.845,woodland);
	vec3 rgb=mix(deep,pigment,smoothstep(.02,.85,lit));
	rgb+=vec3(.20,.163,.076)*smoothstep(.59,1.,lit);
	if(bloom>.002){
		vec3 petals=mix(vec3(.94,.49,.59),vec3(1.,.844,.815),ivory);
		vec3 centre=mix(vec3(.285,.123,.163),vec3(.53,.295,.316),ivory);
		centre+=woodland*vec3(.065,.053,.041);
		vec3 sakura=mix(centre,petals,smoothstep(.075,.64,lit));
		sakura=mix(sakura,vec3(1.,.962,.906),smoothstep(.59,.986,lit)*.94);
		rgb=mix(rgb,sakura,bloom);
	}
	// A second, displaced silhouette keeps shadow inside each reserved quad.
	float cast=texture(TEXTURE,UV+sun_local*.015).a*(1.-smoothstep(.82,1.,length(canopy)));
	float ground=1.-smoothstep(.34,.84,length(canopy+.14*SUN));
	float shade=cast*.47+ground*.23;
	if(woodland>.001) {
		// Taper both the rim and penumbra to zero within the surveyed radius.
		float radius=length(canopy);
		float rim=1.-smoothstep(.85,1.,radius);
		float contact=1.-smoothstep(.26,.975,length(canopy+.155*SUN));
		shade=mix(shade,(cast*.23+contact*.49)*rim,woodland);
		leaf.a*=rim;
	}
	float alpha=leaf.a+(1.-leaf.a)*shade;
	vec3 earth=mix(vec3(.067,.080,.039),vec3(.086,.145,.072),woodland);
	vec3 composite=mix(earth,rgb,leaf.a/max(.0001,alpha));
	COLOR=vec4(composite,alpha)*tint;
}
