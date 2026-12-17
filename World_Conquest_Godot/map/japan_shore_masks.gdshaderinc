// The lossless Japan mask has 3277 rows. The last unpaired row drops
// out on each odd mip, so southern bays drift if we reuse the base UV.
vec2 shore_uv(vec2 uv, int level) {
	return uv * vec2(1.,3277./(floor(3277./float(level))*float(level)));
}

// Keep the dry side of the fine ribbon clear of the coarse water tint.
// The lake mesh already supplies the shallow bed on the other side.
float shore_wet(float coverage) {
	return 1. - smoothstep(.06,.38,coverage);
}
