// Shared, immobile ice on both sides of the Antarctic shelf edge.
// The visible pack boundary follows pressure cracks, not chart triangles.
vec4 landfast_ice(vec2 p, float lod, float footprint, float south, float bank) {
	vec2 grain_ice = textureLod(pattern,p/119.,max(0.,lod+2.10)).rg-.5;
	vec2 seam = textureLod(pattern,(p+3.1*grain_ice)/23.,max(0.,lod+4.48)).rg-.5;
	float lobes = .49*grain_ice.g+.19*seam.r+.073*grain_ice.x;
	float shelf = bank+lobes;
	float apron = smoothstep(.44,.89,shelf);
	float cold = smoothstep(65.,78.,south)*smoothstep(.05,.46,bank);
	float strength = max(apron,smoothstep(.83,.99,bank)) * cold;
	float pressure = abs(.72*grain_ice.r+.35*seam.g+.22*(1.-bank));
	float line = 1.-smoothstep(.004,.038+min(.10,.026*footprint),pressure);
	float rim_light = 1.-smoothstep(.004,.090,abs(shelf-.59));
	float scarp = .095*grain_ice.y + .118*seam.x + .065*rim_light;
	vec3 grounded = vec3(.788,.839,.859)+scarp;
	grounded -= vec3(.19,.12,.064)*line*(.44+seam.r);
	grounded -= vec3(.13,.071,.036)*(1.-apron);
	return vec4(grounded,strength);
}
