shader_type canvas_item;
render_mode unshaded;

// The local x axis follows the tangent. Front flippers pull independently of
// the slow bank and dive, with a quiet gliding interval between each stroke.
varying float stroke;
varying float light;
varying vec2 sun;

void vertex() {
	float t = TIME * TAU / 3600.;
	float n = INSTANCE_CUSTOM.g;
	float beat = (1131.+37.*n)*t + 1.94*n;
	float theta = t*(81.+4.*n)+n*2.07+.036*sin(beat);
	float c = cos(theta);
	float s = sin(theta);
	vec2 axis = vec2(cos(n*1.07),sin(n*1.07));
	mat2 bearing = mat2(axis,vec2(-axis.y,axis.x));
	vec2 swim = bearing*vec2(c,.67*s);
	vec2 tangent = normalize(bearing*vec2(-s,.67*c));
	vec2 side = vec2(-tangent.y,tangent.x);
	float glide = .5+.5*sin(t*(264.+17.*n)+2.*n);
	stroke = (.5+.5*sin(beat+.35*cos(beat)))*smoothstep(.0,.44,glide);
	light = smoothstep(-1.,.75,sin((139.+n*9.)*t+1.53*n));
	sun = vec2(dot(tangent,vec2(-.6,-.8)),dot(side,vec2(-.6,-.8)));
	float size = (1.62-.16*mod(n,3.))*(.88+.12*light);
	VERTEX = swim*INSTANCE_CUSTOM.r + mat2(tangent,side)*VERTEX*size;
}

float oval(vec2 pos, vec2 radii) {
	return (length(pos/radii)-1.)*min(radii.x,radii.y);
}

void fragment() {
	vec2 local = UV-.5;
	float aa = max(.009,fwidth(local.x)*.69);
	vec2 p = vec2(local.x,abs(local.y));
	vec2 q = p-vec2(.115,.12);
	float angle = -.37+.96*stroke;
	vec2 arm = vec2(cos(angle),sin(angle));
	vec2 fin = vec2(dot(q,arm),dot(q,vec2(-arm.y,arm.x)));
	fin.x += 1.56*fin.y*fin.y;
	float fore = oval(fin-vec2(.026,.149),vec2(.055,.175-.039*stroke));
	float hind = oval(p-vec2(-.214,.143),vec2(.079,.045));
	float head = oval(p-vec2(.279,0.),vec2(.105,.077));
	float skin = min(min(fore,hind),head);
	float shell = oval(vec2(local.x+.014,local.y*(1.-local.x*.63)),vec2(.273,.202));
	float body = min(skin,shell);
	float edge = 1.-smoothstep(-aa,aa,body);
	float shade = 1.-smoothstep(.01,.115,oval(local+sun*.085,vec2(.29,.209)));
	vec3 flipper = mix(vec3(.085,.225,.153),vec3(.54,.65,.38),smoothstep(-.044,-.009,skin));
	float eye = 1.-smoothstep(.008,.025,length(p-vec2(.325,.047)));
	flipper *= 1.-eye*.88;
	float plates = abs(fract((p.x+p.y*.34)/.108)-.5)*.11;
	float seam = min(abs(p.y-.076-.012*cos(p.x*54.)),plates);
	vec3 carapace = mix(vec3(.17,.225,.087),vec3(.46,.48,.19),smoothstep(.0,.022,seam));
	carapace += .18*dot(local,sun)*3. + .085;
	carapace = mix(carapace,vec3(.77,.74,.43),smoothstep(-.033,-.017,shell));
	vec3 pigment = mix(flipper,carapace,1.-smoothstep(-aa,aa,shell));
	pigment *= .48+.52*smoothstep(.0,.027,-body);
	pigment = mix(vec3(.025,.206,.223),pigment,.25+.75*light);
	float opacity = edge*(.34+.53*light);
	float alpha = opacity + (1.-opacity)*shade*.22;
	COLOR *= vec4(mix(vec3(.01,.105,.129),pigment,opacity/max(alpha,.001)),alpha);
}
