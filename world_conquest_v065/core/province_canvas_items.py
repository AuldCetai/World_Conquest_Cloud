"""Runtime Canvas IDs only; never part of saves or geometry/image caches."""


def inspection_outline_parts(province,flat_parts,water_boundaries):
    """Outline genuine water rings, never hole-cut fill partitions.

    Explicitly empty boundary metadata means no outline; legacy/land entries
    without water metadata retain their existing flat coordinates.
    """
    if province in water_boundaries:
        return tuple(tuple(v for point in ring for v in point)
                     for ring in water_boundaries[province] if len(ring)>=3)
    return flat_parts.get(province,())


class ProvinceCanvasItems:
    def __init__(self):
        self.reset()

    def reset(self):
        """Forget IDs immediately before the owning Canvas is cleared."""
        self.items = {}
        self._highlight = None

    def record(self, province, role, item):
        self.items.setdefault(province, {}).setdefault(role, []).append(item)

    def highlight(self, canvas, province, parts):
        """Retain inspection polygons across repeated selection-only refreshes."""
        previous = self._highlight
        if previous is not None and previous[:2] == (province, parts):
            return
        old_province, old_parts, ids = previous if previous else (None, (), [])
        if old_province != province or len(ids) != len(parts):
            for item in ids:
                canvas.delete(item)
            if old_province in self.items:
                self.items[old_province].pop('inspection', None)
            ids = []
            self._highlight = None
            for points in parts:
                item = canvas.create_polygon(*points, fill='', outline='#fff2a8', width=2.8,
                    tags=('selected_province_highlight', f'selected_highlight_{province}'))
                ids.append(item)
                self.record(province, 'inspection', item)
        else:
            for item, points in zip(ids, parts):
                canvas.coords(item, *points)
        if ids:
            canvas.tag_raise('selected_province_highlight')
        self._highlight = (province, parts, ids)
