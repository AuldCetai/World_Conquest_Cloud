"""Shared pies using polygon sectors; native Tk arc rounding cannot wrap slices."""
from math import isfinite,ceil,cos,sin,pi

PALETTE = ('#d97706','#0d9488','#7c3aed','#dc2626','#2563eb','#65a30d','#db2777','#7d9aaa')


def draw_pie(canvas, mapping, bounds, background, muted, empty='No data'):
    canvas.delete('all')
    values=[]
    for index, value in enumerate(mapping.values()):
        try:value=float(value)
        except (TypeError,ValueError):continue
        if isfinite(value) and value>0:values.append((index,value))
    if not values:
        canvas.create_text((bounds[0]+bounds[2])/2,(bounds[1]+bounds[3])/2,text=empty,fill=muted)
        return
    # Scale before summing to avoid overflow for large but finite modded weights.
    maximum=max(v for _,v in values);total=sum(v/maximum for _,v in values);start=0
    # Windows arc endpoints may coincide after rounding for a tiny minority;
    # Tk then paints that tiny arc as a full disc. Polygon fans cannot wrap.
    dominant=max(values,key=lambda item:item[1])
    canvas.create_oval(*bounds,fill=PALETTE[dominant[0]%len(PALETTE)],outline=background,width=1)
    cx=(bounds[0]+bounds[2])/2;cy=(bounds[1]+bounds[3])/2
    rx=(bounds[2]-bounds[0])/2;ry=(bounds[3]-bounds[1])/2
    for index,value in values:
        extent=360*(value/maximum)/total
        # Subpixel sectors stay in the dominant base, without a radial scar.
        if index!=dominant[0] and extent*pi/180*max(rx,ry)>=.5:
            steps=max(1,ceil(extent/2));points=[cx,cy]
            for i in range(steps+1):
                angle=(start+extent*i/steps)*pi/180
                points.extend((cx+rx*cos(angle),cy-ry*sin(angle)))
            canvas.create_polygon(*points,fill=PALETTE[index%len(PALETTE)],outline=background,width=1)
        start+=extent
