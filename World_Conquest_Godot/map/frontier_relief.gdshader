shader_type canvas_item;
render_mode unshaded;
uniform sampler2D relief : filter_linear_mipmap,repeat_disable;
uniform sampler2D paper : filter_linear_mipmap,repeat_enable;
uniform sampler2D canopy : source_color,filter_linear_mipmap,repeat_enable;
uniform sampler2D fields : source_color,filter_linear_mipmap,repeat_enable;
uniform vec2 origin;
uniform float span;
uniform bool northern;
uniform float winter = 1.;
// Nominal crown samples per unit area; reserved clearings remain unchanged.
uniform float siberian_tree_density = 1.25;
uniform sampler2D glades : filter_linear, repeat_disable;
uniform sampler2D branches : source_color, filter_linear_mipmap, repeat_enable;
varying vec2 world;
void vertex(){ world=VERTEX; }

void fragment(){
	vec2 p=world;
	float pixel=max(0.001,fwidth(world.x));
	float close=1.0-smoothstep(0.35,4.,pixel);
	vec2 cloud=texture(paper,p/357.).rg-.5;
	vec2 weave=texture(paper,p/47.+cloud*.04).rg-.5;
	float grit=texture(paper,p/7.).g-.5;
	vec2 uv=(p-origin+vec2(18.)+weave*span*.45)/(span*vec2(textureSize(relief,0)));
	vec3 height=texture(relief,uv+.5/vec2(textureSize(relief,0))).rgb;
	float elev=height.r*height.r;
	float slope=height.b;
	float ridges=height.g-.50;
	float latitude=45.8-p.y*.00670833;
	float longitude=128.5+p.x*.00593333;
	float boreal=smoothstep(50.,52.,latitude)*(1.-smoothstep(64.,69.5,latitude));
	float density=northern?mix(1.,siberian_tree_density,boreal):1.;
	float moisture=cloud.g*.67+weave.x*.21+grit*.075;
	float wooded=smoothstep(.15,.55,slope*.84+moisture+.32);
	float crag=smoothstep(.57,.98,slope*.83+elev*.46+moisture*.35);
	float tundra=0.;
	float open=0.;
	float arid=0.;
	vec3 forest=vec3(.135,.318,.223);
	vec3 meadow=vec3(.58,.65,.328);
	vec3 rock=vec3(.451,.442,.361);
	if(northern){
		float belt=latitude+moisture*6.8+elev*13.;
		tundra=smoothstep(64.,72.,belt);
		open=(1.-smoothstep(48.,54.,belt))*(1.-smoothstep(116.,128.,longitude+moisture*4.));
		arid=open*(1.-smoothstep(43.,48.,latitude+moisture*5.))*(1.-smoothstep(108.,119.,longitude));
		forest=mix(vec3(.157,.301,.214),vec3(.215,.32,.294),smoothstep(50.,62.,belt));
		meadow=mix(vec3(.475,.55,.323),vec3(.68,.629,.395),open);
		wooded*=1.-open*.95;
		wooded=clamp(wooded*density,0.,1.);
		rock=vec3(.473,.465,.437);
	}
	vec3 soil=mix(meadow,forest,wooded);
	soil=mix(soil,vec3(.756,.604,.387)+cloud.r*.10,arid);
	soil=mix(soil,vec3(.568,.565,.454)+cloud.r*.13,tundra*.84);
	soil=mix(soil,rock,crag*.79);
	float frost=smoothstep(.51,.91,elev*.92+slope*.28+tundra*.74+moisture*.31);
	if(northern){soil=mix(soil,vec3(.817,.868,.862),frost);}
	vec3 leaf=texture(canopy,(p+weave*.66)/41.).rgb;
	vec3 field=texture(fields,(p+cloud*.74)/31.).rgb;
	float leaflight=dot(leaf,vec3(.26,.55,.19));
	float fieldlight=dot(field,vec3(.25,.55,.2));
	float farms=(1.-smoothstep(.07,.34,slope+elev*.45+moisture*.24))*(northern?.11:.75);
	float lit=mix((leaflight-.34)*wooded*(1.-tundra),fieldlight-.42,farms);
	soil+=vec3(.045,.037,.006)*farms*close;
	soil*=1.+cloud.r*.16+weave.y*.13+grit*.085+lit*.92*close;
	soil*=1.+ridges*.75+cloud.y*slope*.18;
	soil+=vec3(.052,.044,.017)*max(0.,ridges);
	if(northern){
		float drift = texture(paper,p/87.+.12*cloud).b-.5;
		float biome = latitude + elev*8. + moisture*3.1 + drift*1.6;
		float taiga = smoothstep(46.5,53.,biome) * (1.-smoothstep(64.,69.5,biome));
		float deep = smoothstep(48.5,55.5,biome+3.*winter)*(1.-open*.81);
		float snow = max(smoothstep(58.,72.,biome)*.86,deep*max(.26,smoothstep(.1,.79,winter+.24*drift+.18*grit)));
		float woods = clamp(taiga*(.36+smoothstep(-.31,.24,moisture+.41*drift))*(1.-crag*.73)*density,0.,1.);
		vec3 pack = vec3(.804,.861,.872)+(.14*drift+.07*grit+.18*ridges+.068*cloud.x);
		vec3 fir = mix(vec3(.14,.258,.25),vec3(.445,.559,.574),clamp(.47+1.33*weave.x+.65*grit+.85*ridges,0.,1.));
		vec3 frozen = mix(pack,fir,.90*woods);
		if(close>.001 && deep>.001){
			vec2 shift=(texture(paper,p/18.).rg-.5)*3.2;
			float clearing=texture(glades,(p+vec2(7600.,5580.)+shift)/vec2(20160.,7488.)).r;
			float break_up=texture(paper,p/120.+.21*cloud).g-.5;
			float eddy=texture(paper,p/29.+weave*.027).r-.5;
			float cluster=smoothstep(-.34,.08,break_up+.56*drift+.57*eddy+.21*moisture);
			vec2 branch_uv=(p+cloud*37.+weave*4.5+vec2(drift*13.,moisture*11.))/57.;
			branch_uv*=sqrt(density);
			vec4 crown=texture(branches,branch_uv);
			float thicket=smoothstep(.12,.48,woods+drift*.35+cloud.r*.20)*cluster;
			thicket*=.74+.45*smoothstep(-.22,.25,cloud.r+moisture*.55);
			thicket*=1.-smoothstep(.21,.76,clearing+.14*grit+.18*eddy);
			vec4 sapling=texture(branches,mat2(vec2(.6,.8),vec2(-.8,.6))*p/35.*sqrt(density)+cloud*.022);
			float fill=sapling.a*(1.-crown.a)*.93*smoothstep(.23,.71,woods+break_up);
			crown.rgb=mix(crown.rgb,sapling.rgb*.82,fill);
			crown.a=max(crown.a,fill);
			vec3 bough=crown.rgb*(.97+.39*ridges+.18*weave.g+.15*cloud.r);
			vec3 undergrowth=mix(pack,vec3(.245,.351,.369),thicket*woods*.57);
			undergrowth+=.065*grit+.035*weave.x;
			undergrowth=mix(undergrowth,vec3(.61,.612,.55)+grit*.085,smoothstep(.44,.96,clearing)*.42);
			vec3 pinewood=mix(undergrowth,bough,clamp(crown.a*1.18*thicket,0.,1.));
			frozen=mix(frozen,pinewood,close*.91);
		}
		soil=mix(soil,frozen,snow);
		if(close>.01 && snow<.95) {
			float space=texture(glades,(p+vec2(7600.,5580.))/vec2(20160.,7488.)).r;
			soil=mix(soil,vec3(.536,.511,.341)+weave.g*.085,space*close*(1.-snow)*.34);
		}
	}
	float fade = COLOR.a;
	fade += fade*(1.-fade)*(.72*weave.x+.39*grit+.5*cloud.g);
	COLOR=vec4(clamp(soil,vec3(.035),vec3(.96)),smoothstep(.0,.97,fade));
}
