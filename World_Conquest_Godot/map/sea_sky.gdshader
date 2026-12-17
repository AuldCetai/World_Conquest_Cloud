shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform vec2 world_size;
uniform sampler2D peninsula : filter_linear, repeat_disable;
uniform bool peninsula_enabled = false;
uniform float view_zoom = 1.0;
uniform bool natural_shoreline = false;
uniform bool surf_ribbon = false;
uniform bool detailed = true;
uniform bool preview_fx = true;
uniform float preview_clock = -1.0;
varying vec2 world_point;
varying vec4 shore_parameters;

void vertex() {
	world_point = VERTEX;
	shore_parameters = COLOR;
}

#include "res://map/sea_motion.gdshaderinc"
#include "res://map/japan_shore_masks.gdshaderinc"

// Estimate the width of the local bay from two footprints of the existing
// coast mask. Stay continuous across the adjoining Ryukyu chart and leave
// the original signed distance ribbon in charge of the surf itself.
vec4 coastal_water(vec2 p, float sea, float slope, float bay, vec4 wave) {
	vec2 margin = min(p,world_size-p);
	float amount = sea*smoothstep(1.7,6.,view_zoom)*smoothstep(0.,35.,min(margin.x,margin.y));
	if (amount <= .001) return wave;
	vec2 flow = textureLod(pattern,p/179.,0.).rg-.5;
	vec2 silt = textureLod(pattern,p/32.+.056*flow,1.).rg-.5;
	float shelf = smoothstep(.032,.407, .64*bay+.36*slope+.13*flow.r+.085*silt.g);
	float shoal = smoothstep(.13,.41,slope+.116*silt.r);
	vec3 deep = vec3(.064,.255,.368)+.047*flow.r+.023*silt.r;
	vec3 water = mix(deep,vec3(.076,.432,.481)+.044*silt.g,shelf);
	water = mix(water,vec3(.165,.573,.532),shoal);
	// Narrow reed beds and river mouths keep their own bottom tint.
	amount *= 1.-.73*smoothstep(.43,.73,bay);
	float alpha = wave.a + (1.-wave.a)*(.84*amount);
	return vec4(mix(water,wave.rgb,wave.a/max(.0001,alpha)),alpha);
}

void fragment() {
	float hour = (preview_clock < 0.0 ? TIME : preview_clock) / 3600.0;
	if (surf_ribbon) {
		COLOR = preview_fx ? shore_break(-UV.x,world_point,shore_parameters,hour) : vec4(0.);
	} else {
		vec2 p = UV * world_size;
		float coverage = texture(TEXTURE, UV).r;
		float sea = 1.0 - smoothstep(0.12, 0.88, coverage);
		if (natural_shoreline && detailed) {
			sea = mix(sea,shore_wet(coverage),smoothstep(4.,8.,view_zoom));
		}
		float slope = 0.;
		if (natural_shoreline && sea>.001) {
			// Old province boundaries occasionally left a thread of half-wet
			// texels inland. Test the surrounding bank before painting water.
			slope = textureLod(TEXTURE,shore_uv(UV,8),3.).r;
			if (slope>.18) {
				float dry = textureLod(TEXTURE,shore_uv(UV,4),1.66).r;
				float interior = max(smoothstep(.635,.765,dry),smoothstep(.69,.85,slope));
				sea *= 1.-interior*smoothstep(.18,.41,slope);
			}
		}
		float shore = 0.;
		if (!natural_shoreline && sea > .001) {
			shore = smoothstep(.006,.48,textureLod(TEXTURE,UV,3.4).r);
		}
		vec4 wave = sea_and_sky(p,hour,view_zoom,sea,shore,detailed && preview_fx);
		if (natural_shoreline && detailed && sea>.001 && view_zoom>1.7) {
			float bay = textureLod(TEXTURE,shore_uv(UV,16),4.35).r;
			wave = coastal_water(p,sea,slope,bay,wave);
		}
		// The Korean mainland overlaps the old eastern water sheet. Its own
		// terrain shader supplies the breakers on both sides of the join.
		if (peninsula_enabled && p.x < 448.0 && p.y < 1920.0) {
			wave.a *= 1.0 - texture(peninsula,p/vec2(448.,1920.)).r;
		}
		COLOR = wave;
	}
}
