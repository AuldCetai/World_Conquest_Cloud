"""GLSL3.3: persistent geometry, palette updates and screen-width border quads."""
QUAD_VERTEX = '''#version 330
in vec2 corner;
uniform vec4 rect;
uniform vec2 viewport;
uniform vec2 pan;
uniform float zoom;
out vec2 uv;
void main() {
    vec2 p=(rect.xy+corner*rect.zw)*zoom+pan;
    gl_Position=vec4(p.x/viewport.x*2.-1.,1.-p.y/viewport.y*2.,0.,1.);
    uv=corner;
}'''
QUAD_FRAGMENT = '''#version 330
uniform sampler2D image;
uniform int flip_y;
in vec2 uv;
out vec4 color;
void main() { color=texture(image,vec2(uv.x,flip_y==1?1.-uv.y:uv.y)); }'''
FILL_VERTEX = '''#version 330
in vec2 position;
in float province_id;
uniform vec2 viewport;
uniform vec2 pan;
uniform float zoom;
flat out int province;
out vec2 world;
void main() {
    vec2 p=position*zoom+pan;
    gl_Position=vec4(p.x/viewport.x*2.-1.,1.-p.y/viewport.y*2.,0.,1.);
    province=int(province_id); world=position;
}'''
FILL_FRAGMENT = '''#version 330
uniform sampler2D palette;
uniform sampler2D background;
uniform vec2 viewport;
uniform float relief_strength;
uniform float political_opacity;
flat in int province;
in vec2 world;
out vec4 color;
void main() {
    vec4 own=texelFetch(palette,ivec2(province,0),0);
    vec4 control=texelFetch(palette,ivec2(province,1),0);
    vec4 ids=texelFetch(palette,ivec2(province,2),0);
    vec4 paint=own;
    if(ids.x!=ids.y && mod(world.x-world.y,11.)<3.) paint=control;
    vec3 base=texture(background,gl_FragCoord.xy/viewport).rgb;
    vec3 flat_color=mix(base,paint.rgb,paint.a);
    float relief=clamp(dot(base,vec3(.299,.587,.114))/.49,.88,1.08);
    vec3 illustrated=mix(base,mix(paint.rgb,vec3(dot(paint.rgb,vec3(.299,.587,.114))),.12),political_opacity)*relief;
    color=vec4(mix(flat_color,illustrated,relief_strength),1.);
}'''
BORDER_VERTEX = '''#version 330
in vec2 corner;
in vec4 edge;
in vec2 neighbours;
uniform vec2 viewport;
uniform vec2 pan;
uniform float zoom;
uniform int national;
uniform vec3 border_widths;
uniform sampler2D palette;
flat out int enabled;
flat out int coast;
out vec2 local_position;
flat out float segment_length;
flat out float radius;
void main() {
    coast=neighbours.y<0.?1:0;
    if(coast==0 && texelFetch(palette,ivec2(int(neighbours.x),2),0).w>.5 &&
       texelFetch(palette,ivec2(int(neighbours.y),2),0).w>.5) coast=2;
    enabled=1;
    if(national==1) {
        if(coast!=0) enabled=0;
        else if(texelFetch(palette,ivec2(int(neighbours.x),2),0).x==
                texelFetch(palette,ivec2(int(neighbours.y),2),0).x) enabled=0;
    }
    vec2 a=edge.xy*zoom+pan, b=edge.zw*zoom+pan;
    vec2 delta=b-a;
    segment_length=max(length(delta),.00001);
    vec2 tangent=delta/segment_length;
    vec2 normal=vec2(-tangent.y,tangent.x);
    float width=national==1?border_widths.y:(coast==1?border_widths.z:(coast==2?.45:border_widths.x));
    radius=width*.5;
    float extent=radius+.65;
    local_position=vec2(mix(-extent,segment_length+extent,corner.x),corner.y*extent);
    vec2 p=a+tangent*local_position.x+normal*local_position.y;
    gl_Position=vec4(p.x/viewport.x*2.-1.,1.-p.y/viewport.y*2.,0.,1.);
}'''
BORDER_FRAGMENT = '''#version 330
uniform int national;
flat in int enabled;
flat in int coast;
in vec2 local_position;
flat in float segment_length;
flat in float radius;
out vec4 color;
void main() {
    if(enabled==0) discard;
    float distance=length(vec2(local_position.x-clamp(local_position.x,0.,segment_length),local_position.y));
    float coverage=1.-smoothstep(max(0.,radius-.45),radius+.65,distance);
    color=national==1?vec4(.13,.16,.17,coverage*.95):
          (coast==1?vec4(.09,.17,.21,coverage):
           coast==2?vec4(.34,.48,.55,coverage*.58):vec4(.20,.25,.25,coverage*.48));
}'''

ID_FRAGMENT='''#version 330
flat in int province;
out vec4 color;
void main(){int v=province+1;color=vec4(float(v%256),float((v/256)%256),float(v/65536),255.)/255.;}
'''
FOG_FRAGMENT='''#version 330
uniform sampler2D ids;
uniform sampler2D palette;
uniform vec2 viewport;
out vec4 color;
void main(){
    ivec3 rgb=ivec3(round(texture(ids,gl_FragCoord.xy/viewport).rgb*255.));
    int index=rgb.x+rgb.y*256+rgb.z*65536-1;
    float state=index<0?0.:texelFetch(palette,ivec2(index,2),0).z;
    color=state<.5?vec4(.0314,.0588,.0941,1.):
          (state<1.5?vec4(.2235,.2627,.2902,.5):vec4(0.));
}'''

OVERLAY_VERTEX='''#version 330
in vec2 corner;
in vec4 anchors;
in vec2 size;
in vec4 texture_rect;
in vec4 tint;
in vec2 offset;
in float mode;
uniform vec2 viewport;
uniform vec2 pan;
uniform float zoom;
out vec2 uv;
out vec4 shade;
void main(){
    vec2 p=anchors.xy*zoom+pan;
    if(mode>2.5)p+=(offset+(corner-.5)*size)*sqrt(zoom);
    else if(mode>.5){
        vec2 b=anchors.zw*zoom+pan;vec2 delta=b-p;
        vec2 t=delta/max(length(delta),.0001);vec2 n=vec2(-t.y,t.x);
        if(mode<1.5)p=mix(p,b,corner.x)+n*(corner.y-.5)*size.y;
        else p=b+t*(corner.x-.5)*size.x+n*(corner.y-.5)*size.y;
    }else p+=offset+(corner-.5)*size;
    gl_Position=vec4(p.x/viewport.x*2.-1.,1.-p.y/viewport.y*2.,0.,1.);
    uv=texture_rect.xy+corner*texture_rect.zw;shade=tint;
}'''

HIGHLIGHT_FRAGMENT='''#version 330
uniform sampler2D ids;
uniform sampler2D palette;
uniform int inspected;
uniform int hovered;
uniform vec2 viewport;
out vec4 color;
int province_at(vec2 point){
    ivec3 rgb=ivec3(round(texture(ids,clamp(point,vec2(.5),viewport-.5)/viewport).rgb*255.));
    return rgb.x+rgb.y*256+rgb.z*65536-1;
}
void main(){
    vec2 p=gl_FragCoord.xy;int id=province_at(p);
    if(id<0 || (id!=inspected && id!=hovered) || texelFetch(palette,ivec2(id,2),0).z<.5)discard;
    bool edge=province_at(p+vec2(2.,0.))!=id || province_at(p-vec2(2.,0.))!=id ||
              province_at(p+vec2(0.,2.))!=id || province_at(p-vec2(0.,2.))!=id;
    color=vec4(id==inspected?vec3(1.,.78,.22):vec3(.65,.94,1.),edge?1.:(id==inspected?.17:.09));
}'''
OVERLAY_FRAGMENT='''#version 330
uniform sampler2D atlas;
in vec2 uv;
in vec4 shade;
out vec4 color;
void main(){color=texture(atlas,uv)*shade;if(color.a<.01)discard;}
'''
