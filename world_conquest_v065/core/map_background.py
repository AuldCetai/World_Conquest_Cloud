"""Moddable geographic omissions from a campaign's decorative background.

The original assets and other campaigns are preserved. Coordinates are in the
background's map space; omissions never remove playable locations.
"""


def apply_background_exclusions(image, payload, logical_size=None):
    from PIL import ImageDraw
    if not payload:
        return image
    image = image.copy()
    sx,sy=(image.width/logical_size[0],image.height/logical_size[1]) if logical_size else (1,1)
    draw = ImageDraw.Draw(image)
    for exclusion in payload:
        for ring in exclusion['polygons']:
            points=[(point[0]*sx,point[1]*sy) for point in ring]
            draw.polygon(points, fill=exclusion.get('fill','#112738'))
            draw.line([*points,points[0]], fill=exclusion.get('fill','#112738'),width=max(1,round(4*max(sx,sy))),joint='curve')
    return image
