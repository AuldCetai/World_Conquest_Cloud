shader_type canvas_item;
render_mode unshaded, blend_disabled;

uniform sampler2D scene : hint_screen_texture, filter_linear, repeat_disable;
uniform sampler2D noise_map : repeat_enable, filter_linear_mipmap;
uniform sampler2D billows : repeat_enable, filter_linear_mipmap;
uniform sampler2D older : filter_linear, repeat_disable;
uniform sampler2D newer : filter_linear, repeat_disable;
uniform vec2 grid_origin;
uniform vec2 grid_extent;
uniform vec2 system_offset;
uniform vec2 seasons;
uniform float time_s;
uniform float zoom;
uniform float strength = 1.;
uniform float transition = 1.;
uniform bool economy_mode;
varying vec2 world_point;

void vertex() { world_point = VERTEX; }

vec2 warp(vec2 uv) { return texture(noise_map,uv).rg-.5; }
vec3 hashcell(vec2 p) {
	vec3 v = fract(vec3(p.xyx)*vec3(.1031,.1030,.0973));
	v += dot(v,v.yxz+33.33);
	return fract((v.xxy+v.yzz)*v.zyx);
}

// Keep particles in oblique wind coordinates. Different lanes have different
// speeds and distances, so streaks do not travel like a sliding texture.
float streaks(vec2 p, float t, float pitch, float speed, float trail, float density) {
	vec2 wind = vec2(.445,.896);
	float across = dot(p,vec2(wind.y,-wind.x))/pitch;
	float lane = floor(across);
	float seed = hashcell(vec2(lane,3.)).x;
	float cell = trail*4.8;
	float along = (dot(p,wind)-t*speed*(.81+.34*seed))/cell + 8.*seed;
	vec3 h = hashcell(vec2(lane,floor(along)));
	float y = (fract(along)-.5)*cell;
	float x = (fract(across)-.14-.72*h.x)*pitch + y*(h.z-.5)*.043;
	float body = max(.0,1.-abs(y)/(trail*(.27+.54*h.y)));
	return body*(1.-smoothstep(.0,1.08,abs(x)))*smoothstep(h.z-.14,h.z+.18,density);
}

float impacts(vec2 q,float t) {
	vec2 tile = floor(q);
	vec3 pattern = hashcell(tile);
	float age = fract(t*(1.6+pattern.r)+pattern.b);
	vec2 offset = fract(q)-.30-.4*pattern.rg;
	offset.y *= 1.06;
	float radius = age*(.17+.115*pattern.g);
	float width = max(.017,.78/zoom);
	float d = abs(length(offset)-radius);
	float ring = (1.-smoothstep(.0,width,d))*min(1.,.026/width);
	float splash = (1.-smoothstep(.0,.088,length(offset)))*(1.-smoothstep(.03,.24,age));
	return (splash+.76*ring*(1.-age))*smoothstep(.43,.64,pattern.b);
}


// Snowflakes move more slowly and tumble in the wind instead of streaking.
float flakes(vec2 p,float t,float cell,float fall) {
	vec2 q = (p-vec2(fall*.33,fall)*t)/cell;
	vec3 h = hashcell(floor(q));
	vec2 flake = fract(q)-.5-.42*(h.rg-.5);
	flake.x += .128*sin(t*1.76+6.283*h.g);
	flake.y += .083*sin(t*1.22+6.283*h.r);
	float radius = (.72+1.2*h.b)/cell;
	return (1.-smoothstep(.0,radius,length(flake)))*(.4+.60*h.g);
}

// Ocean-basin scale. A national cloud bank becomes less than 12 pixels
// across when the whole Pacific is visible. Read a different front on
// the same wind field instead of tiling unresolved white flecks.
vec3 chart_weather(vec2 p, vec2 transport, vec2 steering, vec2 cell, float humid, vec3 base) {
	vec2 wind = p - transport * .8;
	vec2 lane = vec2(.93*wind.x+.36*wind.y,.93*wind.y-.36*wind.x);
	vec2 trough = textureLod(noise_map,wind/vec2(11159.,7727.)+system_offset.yx,4.6).rg-.5;
	vec2 crest = textureLod(noise_map,vec2(lane.y,-lane.x)/vec2(5711.,3450.)+.21*trough+system_offset,4.1).rg-.5;
	float cover = smoothstep(.034,.193,.80*trough.g+.39*crest.r+.22*steering.g+.12*cell.r+.09*(humid-.5));
	vec2 chart = lane/vec2(3600.,2130.)+.34*trough+.05*crest+.021*steering;
	float lod = max(0.,log2(.51/zoom));
	vec3 top = textureLod(billows,chart,lod).rgb;
	float shadow = textureLod(billows,chart-vec2(.023,.016),max(lod,5.25)).r;
	float solar = smoothstep(.63,1.35,(top.g+top.b)/max(.001,top.r));
	vec3 sky = mix(vec3(.32,.435,.54),vec3(.98,.991,.95),solar);
	vec3 overcast = base*(1.-.23*shadow);
	return mix(base,mix(overcast,sky,.28*top.r),cover);
}

void fragment() {
	vec2 p = world_point;
	vec3 base = texture(scene,SCREEN_UV).rgb;
	vec3 rgb = base;
	// In the mountains a cold monthly weather class favours snow. Islands
	// south of Kyushu stay warm enough for showers even during a cold month.
	vec2 obs_uv = (p-grid_origin+16.)/grid_extent;
	vec3 obs = mix(texture(older,obs_uv).rgb,texture(newer,obs_uv).rgb,transition);
	float season = mix(seasons.x,seasons.y,transition);
	float humid = season*(1.-.78*obs.b)+.78*obs.r;
	float snow = smoothstep(.19,.71,obs.g)*(1.-smoothstep(2200.,2580.,p.y));
	// Advect a large pressure field and smaller pockets of moist air across
	// the same world coordinates. No periodic stripes or camera-relative storms.
	float t = time_s;
	vec2 wind = vec2(1.37,.32);
	// A gentle crosswind changes heading without snapping at month boundaries.
	vec2 transport = wind*t + vec2(5.*sin(t*.032),12.*sin(t*.021));
	vec2 drift = p-transport;
	vec2 steering = textureLod(noise_map,drift/2073.+system_offset.yx,4.4).rg-.5;
	vec2 cell = textureLod(noise_map,drift/1019.+system_offset+.18*steering,4.4).rg-.5;
	vec2 middle = textureLod(noise_map,drift/388.+system_offset.yx+.13*cell,3.5).rg-.5;
	vec2 gust = textureLod(noise_map,(p-transport*.83)/142.+system_offset+.12*middle,2.7).rg-.5;
	float pressure = .71*cell.r+.32*steering.g+.26*middle.g+.11*gust.r+.18*(humid-.51);
	float blanket = smoothstep(.008,.127,pressure);
	float footprint = max(0.,log2(14.4/zoom));
	float horizon = 1.-smoothstep(.045,.215,zoom);
	if (blanket>.001 && horizon<.999) {
		float shelf = smoothstep(.067,.234,pressure);
		float wet = smoothstep(.116,.238,pressure+.105*middle.x+.091*gust.g)*smoothstep(.12,.43,humid);
		float foot = smoothstep(.016,.095,pressure);
		float clearing = 1.-smoothstep(.053,.133,pressure);
		vec2 fold = warp(drift/103. + vec2(.36,.14));
		vec2 curl = warp((drift+fold*6.)/34.+vec2(.62,.085)+t*.00025);
		// Lower-cost shading in atlas and performance views. Keep projected
		// sunlight, shapes and wind continuous at the change of scale.
		float detail = economy_mode ? 0. : smoothstep(1.6,4.8,zoom);
		float macro = 1.-smoothstep(2.,11.,zoom);
		vec2 c0 = (p-transport*.68)/107.+system_offset;
		vec2 flow = warp(c0*1.6+vec2(.0011,-.00075)*t);
		vec2 cu = c0 + .05*flow + .007*warp(c0*5.+.002*t)+.21*cell+.12*middle;
		vec3 high = textureLod(billows,cu,footprint).rgb;
		float cast = textureLod(billows,cu-vec2(.054,.039),max(footprint,5.35)).r;
		// At national scale read a separate high-altitude bank. Crossfade
		// instead of rescaling cloud positions whenever the camera moves.
		float distant = 1.-smoothstep(1.25,5.35,zoom);
		if (distant>.001) {
			vec2 chart = (p-transport*.83)/451.;
			chart = vec2(.93*chart.x+.36*chart.y,.93*chart.y-.36*chart.x);
			chart += .28*steering+.13*cell+.046*middle;
			high = mix(high,textureLod(billows,chart,max(0.,footprint-2.06)).rgb,distant);
			cast = mix(cast,textureLod(billows,chart-vec2(.038,.013),5.24).r,distant);
		}
		vec3 low = vec3(0.);
		float cast2 = 0.;
		if (detail>.001) {
			vec2 cu2 = (p-transport*.91)/73.+vec2(.713,.18)+.035*fold+.008*curl;
			low = textureLod(billows,cu2,footprint+.50).rgb*detail;
			cast2 = textureLod(billows,cu2-vec2(.049,.031),5.1).r*detail;
		}
		float shade = .86*cast+.44*cast2*(.5+.5*foot);
		float water = smoothstep(.013,.109,base.b-base.r)*smoothstep(-.029,.05,base.b-base.g+.072);
		float dark = clamp(shelf*.49+wet*.31+.43*shade,0.,1.08);
		rgb = base*mix(vec3(1.),vec3(.51,.61,.74),dark);
		rgb += vec3(.006,.026,.067)*shelf;
		rgb = mix(rgb,vec3(.205,.336,.414),.13*wet);
		float sliver = smoothstep(.0,.21,fold.y+.5*curl.y+.09)*(1.-smoothstep(.25,.89,shade));
		float beam = smoothstep(-.05,.315,warp(vec2(.65*drift.x-.76*drift.y,.76*drift.x+.65*drift.y)/vec2(36.,245.)+.18).r+curl.r*.12);
		rgb += (vec3(.118,.086,.038)+vec3(.109,.088,.051)*beam)*clearing*sliver*(.20+base);
		vec2 rain_p = p*18.;
		float liquid = wet*(1.-snow)*detail;
		if (liquid>.005 && water>.001) {
			float drop = impacts(p*.84,time_s+.2) + .64*impacts(p*1.32+vec2(.3,8.48),time_s+1.);
			rgb += vec3(.55,.79,.84)*liquid*water*smoothstep(4.,15.,zoom)*.51*drop;
			vec2 spray = warp((p-.27*wind*t)/vec2(8.,3.));
			rgb += vec3(.038,.063,.078)*liquid*water*smoothstep(-.06,.39,spray.g+curl.y*.23);
		}
		// Cool mist and rain curtains are advected with the squall.
		vec2 falling = vec2(dot(drift,vec2(.896,-.445)),dot(drift,vec2(.445,.896)));
		float veil = warp(falling/vec2(25.,139.)-vec2(.008,.04)*t).r;
		float rain = wet*clamp(.86+.53*veil+.38*curl.g,.2,1.05);
		rgb = mix(rgb,vec3(.63,.75,.80),rain*(.082+.16*veil));

		float solar = smoothstep(.63,1.35,(high.g+high.b)/max(.001,high.r));
		vec3 tops = mix(vec3(.32,.435,.54),vec3(1.08,1.045,.954),solar);
		tops *= 1.-vec3(.36,.29,.2)*shelf;
		float mixlow = (low.r*.43+low.g*.57)*(.12+.16*foot+.04*macro);
		vec3 scud = mix(vec3(.42,.53,.61),vec3(.98,.97,.905),low.g/max(.001,low.r));
		rgb = mix(rgb,scud*(1.-shelf*.355),mixlow);
		float coverage = (.75*high.r+.25*high.g)*(.47+.06*macro-.16*wet-.125*distant);
		rgb = mix(rgb,tops,coverage);
		if (liquid>.003) {
			float under = streaks(rain_p, time_s, 6.2, 321., 9.3, rain);
			float middle = streaks(rain_p+vec2(2.,11.), time_s, 11., 439., 14.5, rain*.94);
			float near = streaks(rain_p*vec2(1.,.962), time_s, 23., 587., 21.1, rain*.81);
			float streak = (.205*under+.27*middle+.32*near)*rain*(1.-snow)*detail;
			rgb += vec3(.73,.88,.95)*streak*smoothstep(3.,11.,zoom);
		}
		if (snow*wet*detail>.002) {
			float dust = flakes(rain_p,t,14.,31.)+.78*flakes(rain_p+3.,t,23.,44.);
			rgb += dust*vec3(.64,.74,.79)*snow*wet*detail;
		}
	}
	vec3 weather = mix(base,rgb,strength*blanket);
	if (horizon>.001) {
		vec3 upper = chart_weather(p,transport,steering,cell,humid,base);
		weather = mix(weather,mix(base,upper,strength),horizon);
	}
	COLOR = vec4(weather,1.);
}
