#include "res://map/fast_ice.gdshaderinc"
// Sparse shoreline distance pages. A zero address is open water. The
// continental field refers only to the hidden land on the edge of the survey.
uniform sampler2D shelf_index : filter_nearest, repeat_disable;
uniform sampler2D shelf_depth : filter_linear, repeat_disable;
uniform sampler2D ice_plates : filter_linear_mipmap, repeat_enable;
uniform vec4 shelf_info; // origin XY, world units per page, texels per page
uniform bool southern_chart = false;

float coastal_bank(vec2 p) {
	vec2 cell = (p - shelf_info.xy) / shelf_info.z;
	if (any(lessThan(cell,vec2(0.))) || any(greaterThanEqual(cell,vec2(textureSize(shelf_index,0))))) return 0.;
	vec2 address = round(255.*texelFetch(shelf_index,ivec2(cell),0).rg);
	if (address == vec2(0.)) return 0.;
	// The one-texel apron contains the neighbouring page's samples.
	vec2 pixel = (shelf_info.w+2.) * address + 1. + fract(cell)*shelf_info.w;
	return textureLod(shelf_depth, pixel/vec2(textureSize(shelf_depth,0)), 0.).r;
}

// A sheet broken into pale floes and dark leads. The same tide translates
// each floe and its submerged blue fringe. Both travel over the moving swells.
vec3 drift_ice(vec3 water, vec2 p, float hour, float south, float bank,
               vec2 weather, vec2 eddy, vec2 grain, float footprint) {
	vec2 tide = vec2(1.0, .4) * 11. * sin(TAU*hour*3.) +
				vec2(-.52, .9) * 3. * sin(TAU*hour*7.);
	vec2 q = p - tide;
	// Angle the cold front across the drift. Neighbouring ice tongues
	// then follow different parts of the pressure field at basin scale.
	vec2 front = vec2(.792*q.x-.61*q.y,.61*q.x+.792*q.y);
	vec2 chill = textureLod(pattern,front/vec2(1517.,1168.)+.194*weather+.045*eddy, max(0.,log2(.4*footprint))).rg-.5;
	vec2 wind = vec2(q.x+.34*q.y, q.y-.26*q.x);
	vec2 lead = textureLod(pattern,wind/vec2(3290.,1560.)+.19*weather + .04*chill,max(0.,log2(.33*footprint))).rg-.5;
	float edge = south + 8.5*weather.g + 1.3*eddy.r + 2.75*chill.r + .9*bank + 4.*lead.g;
	float winter = smoothstep(56.,70.,edge);
	if (winter < .001) return water;
	float lod = log2(footprint);
	vec2 pack = textureLod(pattern,q/214.+vec2(.16,.71)+.087*chill,max(0.,lod+1.26)).rg-.5;
	vec2 ridges = textureLod(pattern,q/47.+.061*pack,max(0.,lod+3.45)).rg-.5;
	vec2 drift = q + 47.*weather + 36.*chill + 7.7*pack + 1.8*ridges;
	vec2 cell = textureLod(ice_plates,drift/657.,max(0.,lod-.35)).rg;
	float fracture = cell.r + .064*ridges.r + .019*grain.r;
	float channel = 1.-smoothstep(.016,.117,abs(lead.r+.25*chill.g+.042*pack.g));
	float frost = winter + .36*chill.g + .14*pack.r + .095*pack.g + .042*ridges.r - .32*channel;
	float maturity = smoothstep(.19,.89,frost+.52*(cell.g-.5));
	float gap = mix(1.03,.057,maturity);
	float aa = clamp(.042*footprint,.012,.235);
	float slab = smoothstep(-aa,aa,fracture-gap);
	float shoulder = smoothstep(-aa,aa,fracture-gap+.045);
	float far = 1.-smoothstep(.055,.38,camera_zoom);
	float cover = mix(slab,smoothstep(.24,1.03,frost)*(.81+.38*lead.g),far*.75);
	float rim = (shoulder-slab) * (1.-far);
	vec3 snow = mix(vec3(.58,.78,.825),vec3(.895,.958,.927),.67*cell.g+.28+.43*ridges.g);
	snow += .105*pack.g + .067*grain.r + .047*chill.r;
	// Thin ice catches light on the windward edge. The much smaller chips
	// travel independently and stay in the gaps between large plates.
	if (camera_zoom > .2) {
		vec2 local = (q.yx + vec2(4.,-3.)*sin(TAU*hour*9.) + 2.8*ridges.yx)/161.;
		vec2 chip = textureLod(ice_plates,local,max(0.,lod+1.67)).rg;
		float brash = smoothstep(.31,.77,frost + .21*pack.g + .68*(chip.g-.6));
		float edgelet = chip.r + .19*ridges.r + .05*grain.r - mix(1.,.352,brash);
		float blink = smoothstep(-aa,aa,edgelet) * smoothstep(.20,1.8,camera_zoom);
		vec3 shard = mix(vec3(.21,.56,.64),vec3(.70,.837,.858),smoothstep(.0,.089,edgelet)) + .117*chip.g;
		water = mix(water,shard+.048*grain.g,blink);
		float ridge = textureLod(ice_plates,(drift+vec2(.49,.67))/657.,max(0.,lod-.35)).r;
		float face = clamp((ridge-cell.r)*19.,-1.,1.);
		float lip = 1.-smoothstep(-.01,.07,fracture-gap);
		float relief_lod = smoothstep(.20,.42,camera_zoom);
		snow += vec3(.13,.096,.067)*(face+.12)*lip*relief_lod;
		snow -= vec3(.115,.079,.053)*smoothstep(.6,.81,cell.g)*ridges.r*relief_lod;
	}
	water = mix(water,vec3(.242,.589,.673),rim*.87);
	vec3 ice = mix(water,snow,clamp(cover,0.,1.));
	// Landfast ice at the pole. Unlike the drifting floes it is welded to
	// the shore. Anchor the ridges and their broken blue shadows to world
	// space, even with motion enabled, to soften the stretched chart edge.
	if (bank>.025 && south>65.) {
		vec4 fast = landfast_ice(p,lod,footprint,south,bank);
		ice = mix(ice,fast.rgb,fast.a);
	}
	// Preserve variation on lit floes instead of clipping to pure white.
	return min(ice,vec3(.92))+max(ice-.92,vec3(0.))/(1.+max(ice-.92,vec3(0.))*14.);
}

vec3 bluewater(vec3 sea, vec2 p, float hour, vec2 current, vec2 mottle) {
	// Keep the original East Asian coast. Drift gradually into the new
	// basin well before the old map edge, even when crossing diagonally.
	float outer = max(smoothstep(7900.,11100.,p.x),smoothstep(3630.,6680.,p.y));
	outer = max(outer,smoothstep(2180.,4440.,p.y)*(1.-smoothstep(-4690.,-2780.,p.x)));
	if (outer <= 0.) return sea;
	float footprint = 1./max(camera_zoom,.001);
	vec2 weather = textureLod(pattern,vec2(p.x-.287*p.y,p.y+.287*p.x)/vec2(4700.,3320.) + .032*current,max(0.,log2(.154*footprint))).rg-.5;
	float south = p.y * (16.1/2400.) - 45.8;
	float polar = smoothstep(29.,61.,south+4.5*weather.g+1.3*current.g);
	float warm = 1.-smoothstep(20.,36.,abs(south+weather.r*5.+current.r*1.6));
	float bank = coastal_bank(p);
	float near = smoothstep(1.7,6.,camera_zoom);
	float gyre = .52*weather.r + .21*weather.g + .125*current.r;
	vec3 rgb = sea * mix(vec3(.69,.91,1.02),vec3(.87,.86,.906),polar);
	rgb += mix(vec3(.018,.087,.113),vec3(.039,.10,.118),polar)*gyre;
	rgb += warm*vec3(.0,.030,.020)*(.95+weather.g);
	rgb += polar*vec3(.017,.014,.021);
	if (bank>.0) {
		// Sand fans and coral shallows follow irregular shelf contours.
		vec2 beds = textureLod(pattern,p/64.+.123*current,max(0.,log2(8.*footprint))).rg-.5;
		float level = bank + (.155*current.r+.072*beds.r+.036*mottle.r)*smoothstep(0.,.5,bank);
		float shelf = smoothstep(.025,.955,level);
		float shallows = smoothstep(.65,1.01,level);
		vec3 coastal = mix(vec3(.08,.344,.403),vec3(.123,.507,.505),warm);
		coastal = mix(coastal,vec3(.12,.291,.364),polar);
		vec3 beaches = mix(vec3(.35,.618,.624),vec3(.525,.763,.623),warm);
		coastal = mix(coastal,beaches,shallows*.82);
		coastal *= .73+.17*near+.19*beds.g+.14*current.g;
		float coral = smoothstep(-.10,.17,beds.g+.5*mottle.g+.26*current.r);
		float barrier = smoothstep(.47,.67,level)*(1.-smoothstep(.70,.90,level));
		coastal += vec3(.115,.326,.237)*coral*barrier*warm;
		rgb = mix(rgb,coastal+.35*sea,shelf*.81);
		// Submerged, branching rock gardens sit behind the reef crest.
		// Only their reflected light moves with the two crossing wave trains.
		float lagoon = warm*smoothstep(.35,.68,level)*(1.-smoothstep(.88,.996,level));
		if (detailed && lagoon>.001 && camera_zoom>3.) {
			vec2 cells = textureLod(pattern,(p+2.7*beds+.57*mottle)/14.8,max(0.,log2(35.*footprint))).rg-.5;
			vec2 branches = textureLod(pattern,p/3.9+.16*cells,max(0.,log2(131.*footprint))).rg-.5;
			float leaf = smoothstep(.003,.22, .61*cells.r+.42*branches.r+.38*beds.r);
			float ridge = 1.-smoothstep(.016,.093,abs(cells.g+.52*branches.r));
			vec3 gardens = mix(vec3(.045,.275,.284),vec3(.454,.663,.468),ridge*.8+.28*branches.g);
			float caustic = abs(cells.r + branches.g*.64 + .14*sin(TAU*(1.9*branches.r+hour*418.)));
			gardens += vec3(.126,.179,.104)*(1.-smoothstep(.026,.081,caustic));
			rgb = mix(rgb,gardens,lagoon*leaf*.49*smoothstep(3.,11.,camera_zoom));
		}
		// Only the specular threads are animated. Never move the coastline.
		if (wave_motion && camera_zoom>1.3) {
			float pulse = 14.5*level + .63*beds.g + .17*mottle.g + 243.*hour;
			float lace = glint_band(pulse,.088,.037+.278*footprint);
			rgb += vec3(.21,.249,.23)*lace*coral*shallows*smoothstep(1.3,4.,camera_zoom);
		}
	}
	// West winds push glancing white caps around the Southern Ocean.
	if (wave_motion && polar>.0 && camera_zoom>.22) {
		vec2 wind = vec2(p.x*.941+p.y*.338,p.y*.941-p.x*.338);
		vec2 gust = textureLod(pattern,wind/vec2(44.,108.)-vec2(56.,8.)*hour,max(0.,log2(12.49*footprint))).rg-.5;
		float breaker = .102*wind.x + .37*current.g + .99*gust.r + .09*mottle.g - 243.*hour;
		float width = max(.105*footprint,.012);
		float streak = glint_band(breaker,.026,width);
		float trailing = glint_band(breaker+.104,.07,width);
		float spray = smoothstep(.0,.27,gust.g + .67*mottle.r + .49*current.r);
		float cap = (.43*streak+.16*trailing)*spray;
		float strength = polar*smoothstep(.22,1.35,camera_zoom);
		rgb = mix(rgb,vec3(.735,.844,.849),strength*cap);
	}
	if (south>45.) rgb = drift_ice(rgb,p,hour,south,bank,weather,current,mottle,footprint);
	return mix(sea,rgb,outer);
}
