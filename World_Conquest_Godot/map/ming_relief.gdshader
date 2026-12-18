shader_type canvas_item;
render_mode unshaded;

// Atlas and detail tiles share the same channels and fixed mainland projection.
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform sampler2D groves : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D cropland : source_color, repeat_enable, filter_linear_mipmap;
uniform sampler2D crowns : source_color, repeat_disable, filter_linear_mipmap;
uniform sampler2D boughs : source_color, repeat_disable, filter_linear_mipmap;
uniform sampler2D erosion : repeat_enable, filter_linear_mipmap;
uniform float view_zoom = 1.;
uniform float camera_zoom = 1.;
uniform bool detailed = true;
uniform float preview_clock = -1.;
varying vec2 world_point;
#include "res://map/sea_motion.gdshaderinc"

void vertex() {
	world_point = VERTEX;
}

vec3 seeds(vec2 v) {
	vec3 q = fract(vec3(v.xyx) * vec3(.1031,.1030,.0973));
	q += dot(q,q.yxz+33.33);
	return fract((q.xxy + q.yxx)*q.zyx);
}

// Fields follow gentle folds in the terrain. Use strips with different lengths
// and offsets so a shared bund can serve neighbouring rice plots.
vec3 terraces(vec3 soil, vec2 p, vec2 drift, float wet, float hour) {
	vec2 f = mat2(vec2(.95,.31),vec2(-.31,.95))*(p+drift);
	f /= vec2(3.05,1.42);
	vec3 row = seeds(vec2(floor(f.y),11.));
	f.x = f.x*(.72+.65*row.y)+row.x;
	vec3 randoms = seeds(floor(f));
	vec2 edge = (.5 - abs(fract(f)-.5))*vec2(2.,1.);
	float bund = 1.-smoothstep(.007,.102,min(edge.x,edge.y));
	float furrow = .5+.5*cos(f.y*TAU*5.);
	float flood = wet*smoothstep(.72,.93,randoms.y);
	vec3 leaf = mix(vec3(.453,.54,.208),vec3(.864,.757,.386),randoms.x);
	leaf += .065*furrow*smoothstep(8.,17.,camera_zoom);
	float ripple = sin(TAU*(p.y*.99+p.x*.45+71.*hour));
	leaf = mix(leaf,vec3(.482,.641,.493)+ripple*.038,flood*.77);
	leaf = mix(leaf,soil*.76,bund*.82);
	return mix(soil,leaf,.61);
}

// Fixed samples in world space keep tree crowns still during camera movement.
vec3 copses(vec3 leaf, vec2 p, float hour) {
	vec2 g = mat2(vec2(.894,.448),vec2(-.448,.894))*p/1.02;
	g.x += .5*mod(floor(g.y),2.);
	vec3 randoms = seeds(floor(g));
	vec2 point = fract(g) - .5 + .26*(randoms.xy-.5);
	point.x += .021*sin(TAU*(hour*224.+randoms.y+.015*p.y));
	point *= 1.06+.35*randoms.z;
	vec2 uv = (.5+clamp(point,vec2(-.49),vec2(.49))+floor(randoms.xy*4.))*.25;
	vec4 tree = textureLod(crowns,uv,clamp(log2(116./camera_zoom),.0,4.));
	float mask = (1.-smoothstep(.40,.50,max(abs(point.x),abs(point.y))))*smoothstep(.05,.24,randoms.z);
	return mix(leaf,tree.rgb*(.82+.24*randoms.y),mask*tree.a*.82);
}

// Coincident but differently rotated layers avoid gridded stands. Each
// crown's moving tip remains pinned to the same patch of forest floor.
vec3 stand(vec3 floor_color, vec2 g, float hour, float row, float density) {
	vec3 r = seeds(floor(g));
	vec2 point = fract(g) - .5 + .215*(r.xy-.5);
	float wave = sin(TAU*(hour*156. + .37*r.y+.018*g.y-.029*g.x));
	point.x += (row==.0 ? .032 : .013)*wave;
	point *= .94+.24*r.z;
	vec2 uv = (.5+clamp(point,vec2(-.49),vec2(.49))+vec2(floor(r.x*4.),row))*.25;
	vec4 sprig = textureLod(boughs,uv,clamp(log2((row==.0 ? 62. : 86.)/camera_zoom),.0,4.));
	float mask = (1.-smoothstep(.415,.495,max(abs(point.x),abs(point.y))))*smoothstep(.0,.17,density-r.y*.80);
	vec3 dark = mix(vec3(.096,.196,.137),vec3(.279,.241,.124),step(2.5,row));
	vec3 shade = mix(floor_color,dark,.31*mask*(1.-smoothstep(.15,.43,length(point-vec2(.08)))));
	vec3 sunlit = sprig.rgb*(.77+.22*r.y);
	if (row==.0) {
		float light = smoothstep(.47,.79,sprig.r);
		sunlit *= mix(vec3(.86,.91,1.06),vec3(1.13,1.06,.97),light);
	}
	if (row==1.) sunlit *= vec3(.96,.91,.86);
	return mix(shade,sunlit,sprig.a*mask);
}

vec3 woodlands(vec3 base, vec2 p, float hour, float bamboo, float pine, float tropic) {
	vec2 first = mat2(vec2(.81,.586),vec2(-.586,.81))*p;
	vec2 treetop = mat2(vec2(.98,-.199),vec2(.199,.98))*p;
	vec3 green = copses(base,p,hour);
	if (bamboo>.018) {
		vec3 thicket = stand(base,first/.92,hour,.0,.98);
		thicket = stand(thicket,treetop/1.49,hour,.0,.93);
		thicket = stand(thicket,p.yx/2.28,hour,.0,.66);
		green = mix(green,thicket,bamboo);
	}
	if (pine>.018) {
		vec3 fir = stand(base,first/1.18,hour,1.,.84);
		fir = stand(fir,treetop/1.68,hour,1.,.79);
		green = mix(green,fir,pine);
	}
	if (tropic>.018) {
		vec3 broadleaf = stand(base,first/1.17,hour,2.,.84);
		broadleaf = stand(broadleaf,treetop/1.60,hour,2.,.83);
		green = mix(green,broadleaf,tropic);
	}
	return green;
}

// Gentle intermittent gusts along the Hexi corridor. The dune field stays
// fixed, only the wind-blown grains and the veil above it move.
vec3 dune_sheet(vec3 soil,vec2 p,vec2 curl,float hour,float strength,float close) {
	vec2 axis = mat2(vec2(.907,-.422),vec2(.422,.907))*p;
	vec2 dune = texture(pattern,axis/vec2(57.,26.)+.21*curl).rg-.5;
	vec2 drift = textureLod(pattern,axis/vec2(123.,75.),3.75).rg-.5;
	float flow = axis.y*.145+1.69*drift.y+.42*dune.y+.18*curl.x+.19*sin(.26*axis.x+2.6*drift.x);
	float wave = TAU*flow;
	float slip = smoothstep(.12,.77,sin(wave)*.85+.22*sin(2.*wave));
	float crest = 1.-smoothstep(.0,.087,abs(fract(flow+.52)-.5));
	float dune_body = .21+.74*smoothstep(-.21,.26,dune.x+.66*curl.y+.62*drift.x);
	vec3 sun = vec3(.908,.746,.491);
	vec3 lee = vec3(.659,.466,.289);
	vec3 sand = mix(vec3(.796,.620,.381),mix(sun,lee,slip),dune_body);
	sand += vec3(.083,.070,.055)*crest*dune_body;
	sand *= 1.+.109*dune.y+.103*curl.x+.06*cos(wave);
	if (close>.0) {
		float ribs = sin(TAU*(axis.y*1.76+1.05*dune.y+.43*curl.x));
		float grains = texture(erosion,axis/vec2(23.,12.)).a-.5;
		sand *= 1.+close*(.046*ribs*dune_body*(1.-slip)+.157*grains);
	}
	vec2 gust = texture(pattern,axis/vec2(188.,66.)+.15*curl-vec2(54.,7.)*hour).rg-.5;
	vec2 flecks = texture(pattern,axis/vec2(24.,4.7)+.22*dune-vec2(438.,74.)*hour).rg-.5;
	float sky = smoothstep(-.02,.36,.63*gust.x+.62*gust.y+.23*dune.x);
	float spray = smoothstep(-.035,.33,.79*flecks.x+.56*flecks.y+.22*dune.x);
	sand = mix(sand,vec3(1.,.865,.694),sky*(.18+spray*(.24+.17*close)));
	return mix(soil,sand,strength);
}

void fragment() {
	vec2 p = world_point;
	vec4 field = texture(TEXTURE,UV);
	float d = (field.r-.5)*22.;
	float aa = clamp(fwidth(d)*.60,.035,1.18);
	float hour = (preview_clock<0. ? TIME : preview_clock)/3600.;
	float close = detailed ? smoothstep(2.2,9.,view_zoom) : 0.;
	float fine = detailed ? smoothstep(4.,11.,camera_zoom) : 0.;
	vec2 broad = texture(pattern,p/158.).rg-.5;
	vec2 mottles = texture(pattern,(p+2.9*broad)/34.).rg-.5;
	vec2 silt = texture(pattern,p/6.7).rg-.5;
	float grain = .47*broad.r+.36*mottles.g+.17*silt.g;
	float edge = d + close*(.39*mottles.x+.20*silt.r+.23*broad.g)*(1.-smoothstep(.85,4.,abs(d)));
	float opacity = smoothstep(.015,.16,field.a);
	vec3 bay = vec3(0.);
	vec3 tint = vec3(0.);
	if (edge < aa+.35) {
		float depth = max(.0,-edge);
		float shelf = depth*(1.-.33*mottles.r+.13*broad.g);
		float yellow_sea = 1.-smoothstep(1850.,2390.,p.y);
		float shallows = 1.-smoothstep(1.3,6.7,shelf);
		bay = mix(vec3(.085,.317,.428),vec3(.114,.51,.51),shallows);
		bay = mix(bay,vec3(.60,.760,.607),1.-smoothstep(.04,1.64,shelf));
		bay = mix(bay,vec3(.579,.577,.367),.46*yellow_sea*shallows*smoothstep(-.17,.23,grain));
		bay += .052*mottles.g + .051*broad.r + .018*silt.r;
		if (close>.0) {
			vec4 white = shore_break(depth,p,vec4(.0,.56,.0,1.),hour);
			bay = mix(bay,white.rgb,white.a);
		}
		opacity *= (1.-smoothstep(1.35,9.3,shelf))*(1.-smoothstep(9.4,10.6,depth));
	}
	if (edge >= -aa-.35 && field.a>.01) {
		float h = field.g*field.g*7200.;
		float face = field.b-.5;
		float wood = max(.0,(field.a-.20)*1.25);
		float rainforest = smoothstep(1340.,2580.,p.y+.21*(p.x+2600.)+82.*broad.y);
		float arid = smoothstep(2300.,3910.,-p.x+70.*broad.x)*(1.-smoothstep(620.,1780.,p.y));
		float snow = smoothstep(3530.,4390.,h+440.*mottles.g+420.*grain-245.*face-590.*rainforest);
		float woodland = smoothstep(.145,.735,wood+.44*broad.g+.37*mottles.r+.16*silt.r);
		float humid_hills = smoothstep(1880.,2370.,p.y)*(1.-smoothstep(2910.,3400.,p.y))
			*smoothstep(-4460.,-3710.,p.x)*smoothstep(42.,270.,h)*(1.-smoothstep(1120.,1790.,h));
		float bamboo = humid_hills*smoothstep(-.23,.11,broad.y+.66*grain+.40*wood-.13);
		float pine = max(1.-smoothstep(1050.,1680.,p.y),smoothstep(1470.,2130.,h))*(1.-arid);
		float tropic = smoothstep(2790.,3240.,p.y)*(1.-smoothstep(920.,1700.,h));
		float hexi = smoothstep(3680.,4420.,-p.x)*(1.-smoothstep(1180.,1640.,p.y))
			*(1.-smoothstep(1900.,2450.,h))*(1.-smoothstep(.045,.31,abs(face)));
		woodland = max(woodland,bamboo*smoothstep(.26,.65,wood));
		float valley = (1.-smoothstep(220.,1580.,h))*(1.-smoothstep(.04,.25,abs(face)));
		// Distance to the closest surveyed track and village apron. Let
		// woods recede into clearings, then return in broken orchard belts.
		float mapped = detailed && abs(1./TEXTURE_PIXEL_SIZE.x-272.)>.5 ? smoothstep(2.5,6.8,camera_zoom) : 0.;
		float yard = 0.;
		float verge = 0.;
		float shelter = 0.;
		float dapple = 0.;
		if (mapped>0.) {
			vec2 used = textureLod(SPECULAR_SHININESS_TEXTURE,UV,0.).rg;
			float lane = 3.*(1.-used.x);
			float margin = 5.-7.*used.y;
			vec2 broken = texture(pattern,p/3.2+.22*mottles).rg-.5;
			float meadow = .48*silt.g+.34*mottles.g+.18*broken.r;
			yard = mapped*(1.-smoothstep(-1.16,1.02,margin+1.74*meadow+.71*broken.g));
			verge = mapped*(1.-smoothstep(.19,.89,lane+.76*meadow+.42*broken.y));
			float cover = smoothstep(-.17,.085,meadow+.34*mottles.r+.19*broken.g);
			float hedge = smoothstep(.28,.79,lane)* (1.-smoothstep(1.03,2.81,lane+.86*silt.r));
			float orchard = smoothstep(-1.,.12,margin)*(1.-smoothstep(1.33,4.12,margin+2.25*meadow));
			shelter = mapped*cover*max(hedge*.93,orchard)*smoothstep(.33,.86,lane)*(1.-arid)*(1.-snow);
			woodland = max(woodland,shelter*.94)*(1.-max(yard,.93*verge));
			dapple = max(verge,yard)*(.55*broken.r+.25*silt.g+.20*mottles.x);
		}
		float low = smoothstep(-.21,.19,grain-.31*broad.g);
		vec3 soil = mix(vec3(.394,.488,.237),vec3(.694,.628,.346),low);
		vec3 loess = mix(vec3(.616,.511,.315),vec3(.817,.717,.461),low);
		soil = mix(soil,loess,.86*arid+.12*(1.-rainforest));
		if (hexi>.02) soil = dune_sheet(soil,p,broad,hour,hexi,close);
		vec3 evergreen = mix(vec3(.145,.28,.198),vec3(.308,.434,.196),.48+.85*broad.g+.38*mottles.g);
		evergreen += vec3(-.022,.003,.031)*rainforest;
		evergreen = mix(evergreen,vec3(.258,.419,.173)+.13*grain,bamboo*.7);
		evergreen = mix(evergreen,vec3(.149,.315,.239)+.17*grain,pine*.62);
		evergreen = mix(evergreen,vec3(.105,.326,.195)+.13*grain,tropic*.77);
		if (close>.0) {
			vec3 paddies = texture(cropland,(p+1.4*broad+.18*mottles)/39.).rgb;
			vec3 canopy = texture(groves,(p+2.1*broad+.22*mottles)/31.).rgb;
			soil = mix(soil,paddies,.31*close*valley);
			evergreen = mix(evergreen,canopy,.37*close);
			if (fine>.0) {
				float gardens = valley*(1.-arid)*smoothstep(-.16,.19,broad.x+.78*mottles.y-.28*wood+.18*yard);
				if (gardens>.015) {
					vec3 rice = terraces(soil,p,2.1*broad+.33*mottles,rainforest,hour);
					soil = mix(soil,rice,fine*gardens);
				}
				if (woodland>.12) {
					vec3 top = woodlands(evergreen,p+2.55*broad+.43*mottles,hour,bamboo,pine,tropic);
					if (shelter>.14) {
						vec2 grove = mat2(vec2(.632,-.775),vec2(.775,.632))*(p+.31*silt+.24*broad);
						vec3 shade = stand(top,grove/1.26,hour,1.,.89);
						top = mix(top,shade,shelter*.79);
					}
					evergreen = mix(evergreen,top,fine*woodland);
				}
				if (arid>.12 && h<2690.) {
					float scrub = smoothstep(-.14,.28,broad.x+.6*mottles.y-.17*hexi);
					vec3 brush = stand(soil,p/1.28+1.23*broad,hour,3.,.43*scrub);
					soil = mix(soil,brush,fine*arid);
				}
			}
		}
		float trampled = max(yard*.60,verge*.61);
		vec3 earth = mix(vec3(.556,.489,.304),vec3(.721,.619,.4),.48+.38*low+.14*arid);
		soil = mix(soil,earth+.13*mottles.r+.15*silt.r+.21*dapple,trampled);
		tint = mix(soil,evergreen,woodland*(1.-.63*snow));
		tint *= 1.-.08*shelter-.10*verge*(1.-verge)*3.-.072*yard*(1.-yard)*3.;
		float stone = smoothstep(.29,.64,h/5800.+.82*abs(face)+.14*mottles.r+.07*grain);
		vec3 rock = mix(vec3(.263,.236,.205),vec3(.64,.602,.496),clamp(.48+.70*mottles.r+.41*grain,0.,1.));
		tint = mix(tint,rock,stone*.92);
		vec3 ice = mix(vec3(.50,.596,.643),vec3(.976,.971,.906),clamp(.74+.92*face+.22*silt.g,0.,1.));
		tint = mix(tint,ice,snow*(1.-.3*abs(face)));
		tint *= clamp(1.0+face*(1.15-.42*snow)*(1.-.48*trampled)+.23*grain+.079*mottles.g+.10*silt.r,.48,1.54);
		float rugged = max(stone,smoothstep(.086,.38,abs(face))*.85);
		if (close>.0 && rugged>.017) {
			// Fissures, sun-facing spurs and cool occlusion in high passes.
			vec2 facet = (p+1.2*mottles+1.25*broad)/vec2(26.,20.);
			vec4 bed = texture(erosion,facet)-.5;
			vec4 pebble = texture(erosion,facet.yx*2.35)-.5;
			float cuts = .56*bed.r+.23*pebble.r+.125*bed.g+.092*bed.b;
			float catch_light = .165*(bed.g+bed.b)+.075*(pebble.b+pebble.g)+.07*bed.a;
			float reach = close*rugged*(1.-.56*woodland);
			tint *= 1.+reach*(1.04*cuts+.93*catch_light-.044);
			vec3 cold = vec3(.23,.317,.352);
			float scarp = smoothstep(.13,.47,-face-.44*cuts);
			tint = mix(tint,cold,.23*scarp*reach);
			tint += vec3(.097,.086,.073)*reach*smoothstep(.225,.494,face+.53*cuts);
		}
		float cliff = smoothstep(.035,.31,abs(face)+.18*broad.x+.15*mottles.y);
		vec3 shore = mix(vec3(.857,.788,.536),vec3(.405,.414,.333),cliff);
		shore += .10*silt.r+.075*mottles.x;
		float strand = .58+.25*mottles.g+.23*broad.g-.22*cliff;
		tint = mix(shore,tint,smoothstep(.018,strand,edge));
	}
	COLOR = vec4(mix(bay,tint,smoothstep(-aa,aa,edge)),opacity);
}
