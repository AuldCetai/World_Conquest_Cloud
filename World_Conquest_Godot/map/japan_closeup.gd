extends RefCounted
## Display preference shared by Japan map layers, separate from campaign saves.
static var enabled := true

# Only appearance thresholds move. Culling, picking, icon sizes and camera
# coordinates keep the real zoom, even when crossing the two map styles.
const DETAIL_SCALE := 0.49

static func visual_zoom(zoom: float) -> float:
	return zoom / DETAIL_SCALE if enabled else zoom
