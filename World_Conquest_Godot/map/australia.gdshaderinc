// The physical coast still comes from the shared island triangulation.
// Red = elevation, green = shaded relief, blue = ruggedness, alpha = playas.
// Climate channels are dry cover, dune cover, axial bearing, river moisture.
uniform sampler2D au_hills : filter_linear_mipmap, repeat_disable;
uniform sampler2D au_habitat : filter_linear_mipmap, repeat_disable;
uniform bool au_enabled = false;

bool australian_land(vec2 ll) {
	// All northern cut lines are in open water, between Timor, the
	// Tiwi islands, Cape York, New Guinea and the Louisiades.
	float limit = ll.x < 129. || ll.x > 145. ? 12. : 10.74;
	if (ll.x > 140. && ll.x < 144.) limit = 10.;
	return ll.x > 111.5 && ll.x < 154.5 && ll.y < -limit && ll.y > -44.5;
}

// Blend neighbouring bearings instead of rotating a UV by a changing
// angle. That keeps parallel dune crests from fanning out or shearing.
vec2 au_dune_field(vec2 p, float bearing, float lod) {
	vec2 axis = vec2(cos(bearing),sin(bearing));
	vec2 st = vec2(dot(p,axis),dot(p,vec2(-axis.y,axis.x)));
	vec2 drift = textureLod(pattern,st/vec2(273.,67.),max(0.,lod+2.25)).rg-.5;
	float x = st.y + 6.7*drift.r + 2.9*drift.g;
	vec2 uv = vec2(st.x/242.,x/39.);
	vec2 pile = textureLod(pattern,uv,max(0.,lod+3.04)).rg-.5;
	float flank = textureLod(pattern,uv+vec2(.0,.021),max(0.,lod+3.04)).r
	            - textureLod(pattern,uv-vec2(.0,.021),max(0.,lod+3.04)).r;
	return vec2(pile.x+.29*pile.y,flank);
}

// At game scale exaggerate the sandstone shoulder and neighbouring domes.
// A broken talus skirt blends the footing into the dunes and spinifex.
float au_dome(vec2 q, vec2 scale) {
	return dot(q/scale,q/scale);
}

vec3 au_outcrops(vec3 base, vec2 ll, vec2 cuts, vec2 grain, float lod) {
	vec2 q = (ll-vec2(131.036,-25.345))*vec2(168.54,-149.07);
	vec2 k = (ll-vec2(130.74,-25.30))*vec2(168.54,-149.07);
	bool domes = dot(k,k)<dot(q,q);
	// Keep the exaggerated silhouettes clear of the two provincial borders.
	q = domes ? (k+vec2(-4.7,7.55))*1.48 : (q+vec2(3.55,2.1))*1.21;
	if (dot(q,q)<550.) {
		vec2 axis = domes ? vec2(.815,.58) : vec2(.933,.36);
		q = vec2(dot(q,axis),dot(q,vec2(-axis.y,axis.x)));
		vec2 local = q + 1.15*cuts + .23*grain;
		vec2 uv = local/vec2(10.3,5.25);
		float t = clamp(.48*uv.x+.5,0.,1.);
		uv.y += .15*uv.x+.22*sin(4.9*t)-.06*cos(11.*t);
		uv.y *= 1.29-.54*t;
		float r = mix(length(uv),pow(dot(uv*uv,uv*uv),.25),.42);
		r += .14*cuts.y+.14*cuts.x;
		if (domes) {
			local += 1.28*cuts;
			float d = au_dome(local+vec2(2.4,1.8),vec2(4.4,5.7));
			d=min(d,au_dome(local+vec2(7.5,2.1),vec2(3.45,3.8)));
			d=min(d,au_dome(local+vec2(4.,-4.9),vec2(3.8,3.55)));
			d=min(d,au_dome(local+vec2(-4.8,2.),vec2(4.1,5.6)));
			d=min(d,au_dome(local+vec2(-1.9,-4.6),vec2(2.85,3.1)));
			d=min(d,au_dome(local+vec2(-7.3,-4.7),vec2(4.1,2.83)));
			d=min(d,au_dome(local+vec2(-10.2,1.2),vec2(2.5,3.6)));
			r = sqrt(d);
		}
		float veins = textureLod(pattern,(local+.24*grain)/vec2(4.,16.),max(0.,lod+5.9)).r-.5;
		float edge = r + .09*cuts.y + .05*grain.y + .08*veins;
		float ray = (dFdx(edge)*.78+dFdy(edge)*.61)*camera_zoom*(domes?3.7:5.7);
		float flank = smoothstep(domes?.1:.44,.94,edge);
		float crest = 1.-smoothstep(.88,1.06,edge);
		float crack = 1.-smoothstep(.0,.072,abs(veins+.13*grain.x));
		vec3 rock = mix(vec3(.744,.319,.145),vec3(.573,.239,.138),flank);
		rock += vec3(.192,.138,.071)*clamp(-ray,-1.,1.)*(.23+.77*flank);
		rock *= 1.+.26*veins+.18*grain.g-.20*crack*flank;
		float skirt = 1.-smoothstep(.91,1.36,edge+.22*grain.x);
		vec3 foot = mix(base,vec3(.401,.239,.156)+.23*grain.x,skirt*.65);
		base = mix(base,mix(foot,rock,crest),smoothstep(.13,.72,camera_zoom));
	}
	return base;
}

vec3 australian_relief(vec2 p, vec2 ll, float depth, float lod, float close, vec2 mass, vec2 cuts, vec2 grain) {
	vec2 warp = mass*4.8 + cuts*2.35 + grain*.68;
	vec2 uv = vec2(ll.x-111.5,-ll.y-9.5)/vec2(43.,35.);
	vec4 dem = textureLod(au_hills,uv+warp/vec2(7247.,5217.),max(0.,lod-1.88));
	vec4 region = textureLod(au_habitat,uv+(3.4*warp+mass*6.)/vec2(7247.,5217.),max(0.,lod-2.67));
	vec2 country = textureLod(pattern,(p+58.*mass)/760.,max(0.,lod-.1)).rg-.5;
	float rough = smoothstep(.08,.58,dem.b+.045*cuts.x);
	float slope = dem.g-.5;
	float pan = smoothstep(.06,.89,dem.a+.145*cuts.x+.075*grain.y);
	float stream = region.a*(1.-pan);
	float dry = clamp(region.r+.091*country.g+.068*mass.x-.23*stream,0.,1.);
	float sand = smoothstep(.07,.88,region.g+.16*mass.y+.085*cuts.x)*(1.-rough)*(1.-pan);
	float tone = .64*country.r+.36*mass.y+.20*cuts.g;
	float wind = .27*mass.g+.18*cuts.r+.10*grain.y;
	float outback = smoothstep(.46,.79,dry+wind*.35);
	float ferrous = smoothstep(.66,.99,dry+.27*country.r+.14*mass.x+dem.r*.29);
	// Limestone plain, rocky gibber, ochre sand and iron-rich uplands.
	vec3 scrub = mix(vec3(.47,.469,.246),vec3(.696,.56,.331),clamp(.6+tone+wind,0.,1.));
	vec3 red = mix(vec3(.669,.515,.328),vec3(.675,.373,.214),ferrous);
	red += vec3(.182,.155,.106)*tone;
	vec3 sandplain = mix(vec3(.82,.59,.322),vec3(.736,.398,.205),clamp(.53+tone+.27*mass.x,0.,1.));
	float limestone = smoothstep(122.,126.,ll.x)*(1.-smoothstep(131.,134.,ll.x))
				   *smoothstep(28.8,31.2,-ll.y+.9*mass.x)*(1.-rough);
	vec3 soil = mix(scrub,red,outback);
	soil = mix(soil,vec3(.656,.561,.366)+.16*tone,.74*limestone);
	soil = mix(soil,sandplain,.81*sand);
	// The eastern escarpment, the north and the cool Tasmanian interior
	// keep separate canopy colours, with grassy gaps at lower elevations.
	float tropic = 1.-smoothstep(17.,29.,-ll.y);
	float cold = smoothstep(34.,43.,-ll.y);
	float trees = 1.-smoothstep(.17,.61,dry+.92*wind-.057*rough);
	vec3 forest = mix(vec3(.257,.375,.182),vec3(.122,.307,.181),tropic);
	forest = mix(forest,vec3(.196,.299,.213),cold);
	forest += vec3(.14,.17,.086)*tone;
	vec3 grass = mix(vec3(.346,.473,.229),vec3(.604,.563,.285),smoothstep(.23,.61,dry+.39*wind));
	vec3 earth = mix(grass,soil,smoothstep(.41,.70,dry+wind*.26));
	earth = mix(earth,forest,trees);
	earth *= 1.-.095*stream;
	float arid_rock = smoothstep(.44,.8,dry);
	vec3 rock = mix(vec3(.455,.448,.359),vec3(.54,.283,.15),arid_rock);
	rock += vec3(.33,.31,.25)*tone;
	float crags = smoothstep(.32,.89,rough+.70*wind+.2*grain.y+.21*dem.r);
	earth = mix(earth,rock,crags*mix(.30,.86,arid_rock));
	float summit = smoothstep(.67,.92,dem.r+.08*cold+.09*cuts.y+.05*grain.x);
	earth = mix(earth,vec3(.73,.741,.694)+.22*grain.y,summit);
	float light = (1.21+.53*(1.-smoothstep(.14,1.3,camera_zoom)))*slope;
	light += (.25*cuts.y+.11*mass.y+.12*grain.x)*(.46+.95*rough);
	// Broken linear dunes: light-facing sand, a dark slip face and sparse
	// patches of scrub collecting in the hollows between ridges.
	if (sand>.015 && camera_zoom>.105) {
		float bearing = region.b*14.;
		float step_angle = 3.14159265/14.;
		vec2 delta = p + 1.8*mass + .46*cuts + .18*grain;
		vec2 dune = mix(au_dune_field(delta,floor(bearing)*step_angle,lod),
		                au_dune_field(delta,(floor(bearing)+1.)*step_angle,lod),
		                smoothstep(.25,.75,fract(bearing)));
		float patchiness = smoothstep(-.30,.26,.81*mass.y+.61*country.g+.22*cuts.x);
		float gain = sand*(.30+.6*patchiness)*smoothstep(.105,.84,camera_zoom);
		light += gain*(.64*dune.g+.24*dune.r+.063*grain.g);
		float bed = smoothstep(.115,.36,-dune.r+.37*grain.x+.17*mass.x);
		earth = mix(earth,vec3(.432,.375,.206),gain*bed*.35);
	}
	if (close>.0) {
		vec4 detail = textureLod(ground,(p+warp*.18)/28.,max(0.,lod+5.13));
		if (trees>.04) {
			vec2 local = (p+1.9*mass+.34*cuts)/31.;
			vec3 leaf = textureLod(groves,local,max(0.,lod+5.05)).rgb;
			vec3 bush = textureLod(groves,vec2(.89*local.y-1.22*local.x,1.22*local.y+.89*local.x),max(0.,lod+5.67)).rgb;
			earth = mix(earth,mix(leaf,bush,smoothstep(-.2,.3,mass.x+cuts.g)),.46*close*trees*(1.-summit));
		}
		float veins = textureLod(pattern,(p+.24*grain+1.15*cuts)/vec2(6.6,4.7),max(0.,lod+6.)).g-.5;
		float fissure = 1.-smoothstep(.0,.08,abs(veins+.32*grain.g));
		light += close*(.23*(detail.r-.5)+.13*(detail.a-.5)+rough*(.35*veins-.18*fissure));
		earth *= 1.-.36*close*detail.g*(1.-trees);
	}
	earth *= clamp(1.+light,.46,1.58);
	earth += vec3(.004,.013,.024)*smoothstep(.03,.24,-light);
	if (pan>.001) {
		vec3 salt = mix(vec3(.81,.659,.535),vec3(.895,.852,.719),smoothstep(-.2,.26,wind+tone));
		salt += .09*grain.r+.12*cuts.y;
		earth = mix(earth, mix(vec3(.584,.447,.324),salt,smoothstep(.28,.92,pan)),pan);
	}
	if (abs(ll.x-130.9)<.38 && abs(ll.y+25.32)<.28) earth = au_outcrops(earth,ll,cuts,grain,lod);
	float shore = (1.-smoothstep(-.21,1.17+.59*wind,depth)) * smoothstep(.04,.67,camera_zoom);
	vec3 beach = mix(vec3(.842,.771,.551),vec3(.425,.395,.32),rough) + .18*grain.x;
	return mix(earth,beach,shore);
}
