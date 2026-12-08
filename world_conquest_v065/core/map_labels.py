"""Deterministic, pan-independent label packing in zoomed map pixels."""
from math import floor


def label_style(zoom,detail):
    capital=max(7,min(9,round(6+zoom*.6)))
    settlement=max(8,min(10,round(7+zoom*.65)))
    threshold={'Low':3.5,'Standard':2.75,'High':2.0}[detail]
    return capital,settlement,zoom>=threshold


def layout_labels(candidates,measure,gap=5,cell=96):
    """Candidates: (priority, key, text, pixel_x, pixel_y, font_size).

    Capitals sort first. Keys break ties independent of dictionary order. No camera
    coordinates enter this function, so panning cannot shuffle retained labels.
    """
    occupied={};result={}
    def cells(box):
        a,b,c,d=box
        return [(x,y) for y in range(floor(b/cell),floor(d/cell)+1) for x in range(floor(a/cell),floor(c/cell)+1)]
    for priority,key,text,x,y,size in sorted(candidates,key=lambda row:(row[0],row[1])):
        width,height=measure(text,size)
        for dx,dy in ((9,-height-7),(9,8),(-width-9,-height-7),(-width-9,8)):
            box=(x+dx-gap,y+dy-gap,x+dx+width+gap,y+dy+height+gap)
            buckets=cells(box)
            if any(box[0]<other[2] and box[2]>other[0] and box[1]<other[3] and box[3]>other[1]
                   for bucket in buckets for other in occupied.get(bucket,())):continue
            result[key]=(text,(x+dx,y+dy),size,box)
            for bucket in buckets:occupied.setdefault(bucket,[]).append(box)
            break
    return result
