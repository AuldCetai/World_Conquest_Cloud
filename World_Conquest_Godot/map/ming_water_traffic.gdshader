shader_type canvas_item;
render_mode unshaded;

// The shore mesh and all moving boats share one draw. Lookup rows contain
// surveyed XY plus a unit tangent at equal distances down the channel.
uniform sampler2D tracks : filter_nearest, repeat_disable;
uniform bool motion_enabled = true;
uniform float closeup = 0.0;
uniform float atlas_width = 0.0;
varying vec2 local;
varying float style;
varying float speed;
varying vec4 tint;

void vertex() {
	tint = COLOR;
	style = -1.;
	local = vec2(0.);
	speed = 0.;
	// Only animated boats use non-negative UVs. Collapse their quads when
	// motion is disabled and keep the static landing geometry in this draw.
	if (UV.x >= 0. && !motion_enabled) {
		VERTEX = vec2(0.);
	} else if (UV.x >= 0.) {
		int row = int(floor(UV.y*.5));
		vec4 trip = texelFetch(tracks,ivec2(0,row),0);
		style = trip.x;
		float phase = fract(trip.z+TIME/3600.*trip.y);
		float at = phase;
		float direction = 1.;
		speed = 1.;
		if (style<.5) {
			// Double-ended ferries slow down, load passengers then back out.
			at = clamp(.5-.55*cos(TAU*phase),0.,1.);
			direction = phase>.5 ? -1. : 1.;
			speed = smoothstep(0.,.26,min(at,1.-at));
		} else {
			// The dark underside of a bridge hides through traffic on entry.
			tint.a *= smoothstep(0.,.034,min(at,1.-at));
		}
		int last = textureSize(tracks,0).x-1;
		float station = 1.+at*float(last-1);
		int start = int(floor(station));
		vec4 a = texelFetch(tracks,ivec2(start,row),0);
		vec4 b = texelFetch(tracks,ivec2(min(start+1,last),row),0);
		vec4 sample_at = mix(a,b,fract(station));
		vec2 forward = normalize(sample_at.zw)*direction;
		vec2 right = vec2(-forward.y,forward.x);
		local = vec2(UV.x*2.-1.,(UV.y-2.*float(row))*3.-1.5);
		// Keep the pivot on the centre of the hull, even for long wakes.
		local.y += .76;
		vec2 position = sample_at.xy + .012*sin(TAU*(trip.z+TIME/3600.*829.))*right;
		VERTEX = position + trip.w*(right*local.x-forward*local.y);
	}
}

float ink(float edge,float feather) {
	return 1.-smoothstep(-feather,feather,edge);
}

void fragment() {
	if (style < -.5) {
		COLOR = tint;
	} else {
		vec2 p = local;
		vec2 q = abs(p);
		float aa = clamp(fwidth(p.x)*.58,.008,.105);
		float raft = step(1.5,style);
		float ferry = 1.-step(.5,style);
		float width = mix(.198,.264,raft);
		float bend = q.y*q.y*mix(.58,.14,raft);
		float side = max(q.x-width+bend,q.y-.51);
		float hull = ink(side,aa);
		vec3 timber = mix(vec3(.254,.153,.092),vec3(.633,.365,.132),raft);
		vec3 deck = mix(vec3(.854,.649,.384),vec3(.747,.476,.26),raft);
		float rail = smoothstep(-.086,-.041,side);
		vec3 paint = mix(deck,timber,rail);
		float stripe = smoothstep(.49,.82,cos((raft>.5?p.x:p.y)*70.));
		paint *= 1.-stripe*.24;
		float beam = ink(abs(q.y-.326)-.025,aa);
		paint = mix(paint,timber,beam);
		float cover = ink(max(q.x-.153,q.y-.173),aa);
		vec3 roof = mix(vec3(.55,.245,.09),vec3(.182,.218,.193),ferry);
		roof *= 1.32-.63*smoothstep(-.07,.05,p.x);
		paint = mix(paint,roof,cover*(1.-raft));
		// Individual grain bales lashed to bamboo. Junks carry a ribbed sail.
		if (style>1.5) {
			float bale = ink(max(abs(q.x-.11)-.086,q.y-.152),aa);
			paint = mix(paint,mix(vec3(.71,.47,.17),vec3(.91,.73,.38),step(.0,p.x)),bale);
		}
		if (style>.5 && style<1.5) {
			float camber = p.y+.081-.89*p.x*p.x+.32*p.x;
			float sail = ink(max(abs(camber)-.117,q.x-.298),aa);
			vec3 linen = mix(vec3(.96,.82,.53),vec3(.59,.325,.154),.31+.3*sin(78.*p.x));
			paint = mix(paint,linen,sail);
			hull = max(hull,sail);
		}
		float shadow = ink(max(abs(p.x-.044)-width+bend,abs(p.y-.047)-.5),aa);
		float wake = ink(abs(q.x-.089-.221*p.y)-.029,aa);
		wake *= smoothstep(.11,.54,p.y)*(1.-smoothstep(.42,1.98,p.y))*speed;
		float streak = .49+.33*sin(28.*p.y-TAU*TIME/3600.*966.+p.x);
		float foam = max(wake*(.55+.45*streak),ink(abs(side-.032)-.018,aa)*.46*speed);
		vec4 water = vec4(mix(vec3(.038,.132,.14),vec3(.81,.928,.83),foam),max(foam*.79,shadow*.74));
		COLOR = mix(water,vec4(paint,1.),hull)*tint;
	}
}
