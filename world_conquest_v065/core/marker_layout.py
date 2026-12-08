"""Deterministic screen-space army placement without changing province geometry."""
def layout_markers(provinces,center,zoom,capitals=(),view=None):
    occupied=[];anchors={};collapsed=set()
    scale=max(1.,zoom**.5);width,height=48*scale,18*scale
    def overlap(a,b):return not(a[2]<=b[0] or b[2]<=a[0] or a[3]<=b[1] or b[3]<=a[1])
    for province in sorted(capitals):
        x,y=center(province);occupied.append((x*zoom+8*zoom-4,y*zoom-10*zoom-6,x*zoom+8*zoom+85,y*zoom-10*zoom+6))
    for province,count in sorted(provinces.items()):
        x,y=center(province);x*=zoom;y*=zoom
        if view and not(view[0]*zoom-40<=x<=view[2]*zoom+40 and view[1]*zoom-40<=y<=view[3]*zoom+40):continue
        chosen=None
        # Prefer original position; bounded displacement keeps provenance legible.
        for dx,dy in ((0,0),(0,24*scale),(0,-28*scale),(42*scale,0),(-42*scale,0),(42*scale,24*scale),(-42*scale,24*scale)):
            box=(x+dx-width/2,y+dy-height/2,x+dx+width/2,y+dy+height/2)
            if not any(overlap(box,b) for b in occupied):chosen=(dx,dy,box);break
        if chosen is None:
            collapsed.add(province);chosen=(0,0,(x-width/2,y-height/2,x+width/2,y+height/2))
        dx,dy,box=chosen;occupied.append(box);anchors[province]=((x+dx)/zoom,(y+dy)/zoom)
        # Multiple armies use one expandable stack plaque to avoid tall stacks.
        if count>1:collapsed.add(province)
    return anchors,collapsed
