shader_type canvas_item;
render_mode unshaded;

// The integer part of U identifies the local wind phase. Keep the same
// displacement on all four corners of a traveller, animal or smoke quad.
uniform bool motion_enabled = true;
uniform float life : hint_range(0.,1.) = 0.;

void vertex() {
	float phase = floor(UV.x) * (TAU/127.);
	UV.x = fract(UV.x);
	vec2 cell = UV * 8.;
	float stamp = floor(cell.x) + 8. * floor(cell.y);
	float t = (motion_enabled ? TIME : 0.) * (TAU/3600.);
	if (stamp >= 32. && stamp < 48.) {
		float wind = .032 * sin(t*491.+phase) + .018 * sin(t*809.+phase*2.);
		VERTEX.x += life * wind * (1.-.6*fract(cell.y));
	} else if (stamp == 57.) {
		float age = fract(t * (1055./TAU) + phase/TAU);
		VERTEX += vec2(.52*age+.07*sin(t*1120.+phase),-.74*age);
		COLOR.a *= life * sin(PI*age) * (1.-.45*age);
	} else if (stamp == 60. || stamp == 63.) {
		float pace = t * (stamp==60. ? 177. : 301.) + phase;
		VERTEX += vec2(.19*sin(pace),.018*sin(pace*7.)) * life;
		COLOR.a *= life;
	}
}
