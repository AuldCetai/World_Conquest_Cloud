shader_type canvas_item;
render_mode unshaded;

// Each plan piece reaches its authored edge at |UV| = 1. Its padded
// perimeter lets the same mesh fade across a pixel outside the contour.
// Zero on an axis leaves it unfiltered (rails, curved strips and hulls).
void fragment() {
	vec2 density = 1.0 / max(fwidth(UV), vec2(0.001));
	// A line thinner than one pixel can cover only a fraction of that
	// pixel, even when its centre lands exactly on a sample.
	vec2 area = min(0.5 + (1.0 - abs(UV)) * density, 2.0 * density);
	COLOR.a *= clamp(area.x, 0.0, 1.0) * clamp(area.y, 0.0, 1.0);
}
