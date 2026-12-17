shader_type canvas_item;
render_mode unshaded;
uniform sampler2D pattern : repeat_enable, filter_linear_mipmap;
uniform vec4 extent;
varying vec2 world_point;

void vertex() {
	world_point = VERTEX;
}

void fragment() {
	// No terrain, lighting or simulation data is sampled through the veil.
	// Fade only at the remote edge of the survey beyond the playable sheet.
	vec2 margin = min(world_point - extent.xy, extent.zw - world_point);
	float opacity = smoothstep(0.,260.,min(margin.x,margin.y));
	vec2 vapour = texture(pattern,world_point/530.).rg;
	float grain = texture(pattern,world_point/70. + vapour*.12).b;
	float depth = smoothstep(.25,.83,.5*vapour.r+.32*vapour.g+.18*grain);
	COLOR = vec4(mix(vec3(.002,.003,.006),vec3(.025,.034,.045),depth),opacity);
}
