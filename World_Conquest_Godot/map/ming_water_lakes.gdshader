shader_type canvas_item;
render_mode unshaded;

// The shore factor is a surveyed 1.85-unit shelf including the islands.
// Use the campaign's river palette. Keep bank texture fixed while only the
// broken glints drift, so shallow parts do not crawl up and down the shore.
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform float closeup = 0.0;
uniform float atlas_width = 0.0;
varying vec2 world;

void vertex() {
	world = VERTEX;
}

void fragment() {
	float atlas = smoothstep(.01,.27,atlas_width);
	float footprint = max(length(dFdx(world)),length(dFdy(world)));
	float detail = 1.0-smoothstep(.22,1.14,footprint);
	vec2 weather = texture(pattern,world/105.).rg;
	vec2 grain = texture(pattern,world/12.3).gr;
	float shore = clamp(UV.x + .21*(grain.x-.5) + .09*(grain.y-.5),0.,1.);
	float shelf = smoothstep(.04,.91,shore);
	float depth = mix(weather.r,weather.g,.46);
	vec3 pelagic = mix(vec3(.105,.337,.421),vec3(.23,.48,.506),depth);
	vec3 shallows = mix(vec3(.37,.592,.51),vec3(.193,.557,.535),closeup);
	vec3 reeds = mix(vec3(.275,.456,.34),vec3(.728,.672,.48),grain.g);
	vec3 base = mix(shallows,pelagic,shelf);
	base = mix(reeds,base,smoothstep(.0,.32,shore));
	float cycle = TIME/3600.;
	vec2 ripples = world*vec2(.059,.148)+weather*.103;
	vec2 drift = texture(pattern,ripples-vec2(79.,-47.)*cycle).rg;
	float glint = smoothstep(.59,.805,drift.x*.46+drift.y*.54);
	float wave = .5+.5*sin(world.y*5.7+drift.g*6.2+cycle*4200.);
	base += detail*(vec3(.19,.27,.25)*glint*wave + (drift.x-.5)*.064);
	base = mix(base,vec3(.081,.284,.342),atlas*.75);
	float alpha = mix(.48+.52*smoothstep(.0,.26,shore),.99,atlas);
	COLOR = vec4(base,alpha*COLOR.a);
}
