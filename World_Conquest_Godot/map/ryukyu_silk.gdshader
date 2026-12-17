shader_type canvas_item;
render_mode unshaded;

// In plan view the upright pole projects to a round cap. Only the folded
// upper edge of the silk is visible, with its shadow cast to the southeast.
const vec2 PIN = vec2(.18,.5);
varying float phase;
void vertex() {
	VERTEX += vec2(.5) - PIN;
	phase = COLOR.r*TAU;
	COLOR.r = 1.;
}

void fragment() {
	vec2 p = UV - PIN;
	float x = clamp(p.x/.69,0.,1.);
	float t = TIME * (TAU / 3600.);
	float gust = sin(t*784.+phase);
	float fold = 7.6*x-t*1835.+phase;
	float bend = x*(.082*gust+.059*sin(fold));
	float half_width = mix(.065,.024,x) + .014*cos(fold);
	float edge = p.y-bend;
	float pixel = length(vec2(dFdx(p.x),dFdy(p.x)));
	float aa = max(.01,pixel*.57);
	float ends = max(-p.x,p.x-.69);
	float silk = 1.-smoothstep(-aa,aa,max(ends,abs(edge)-half_width));
	float shade = .39*(1.-smoothstep(.018,.075+aa,max(ends,abs(edge-.14))));
	float rim = 1.-smoothstep(.093-aa,.093+aa,length(p));
	float cap = 1.-smoothstep(.056-aa,.056+aa,length(p+vec2(.01,.014)));
	vec3 cloth = mix(vec3(.48,.061,.033),vec3(.93,.263,.093),.48+.31*cos(fold)-edge*3.);
	vec3 pigment = mix(vec3(.17,.115,.06),cloth,silk);
	pigment = mix(pigment,mix(vec3(.26,.17,.082),vec3(1.,.81,.42),cap),rim);
	float alpha = max(max(silk,rim),shade)*(1.-smoothstep(.11,.21,pixel));
	COLOR *= vec4(pigment,alpha);
}
