"""Exact 3x3 maximum for 8-bit fog alpha, with replicated source edges."""

def dilate3(alpha):
    """Separable maximum; identical to PIL MaxFilter(3) for L images.

    Offset wraps: replace each wrapped edge with the original edge before max.
    Four linear max passes replace a general square rank filter. All temporary
    buffers have the bounded regional alpha dimensions; nothing is retained.
    """
    from PIL import ImageChops
    width,height=alpha.size
    left=ImageChops.offset(alpha,1,0)
    left.paste(alpha.crop((0,0,1,height)),(0,0))
    right=ImageChops.offset(alpha,-1,0)
    right.paste(alpha.crop((width-1,0,width,height)),(width-1,0))
    horizontal=ImageChops.lighter(ImageChops.lighter(left,right),alpha)
    above=ImageChops.offset(horizontal,0,1)
    above.paste(horizontal.crop((0,0,width,1)),(0,0))
    below=ImageChops.offset(horizontal,0,-1)
    below.paste(horizontal.crop((0,height-1,width,height)),(0,height-1))
    return ImageChops.lighter(ImageChops.lighter(above,below),horizontal)
