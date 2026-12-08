"""Camera-independent, slightly curved single paths through ordered waypoints."""
from math import hypot
def smooth_path(points,steps=8):
    points=tuple(points)
    if len(points)<2:return points
    if len(points)==2:
        a,b=points;dx,dy=b[0]-a[0],b[1]-a[1];length=hypot(dx,dy)
        bend=min(8.,length*.08);normal=(-dy/length,dx/length) if length else (0.,0.)
        c=((a[0]+b[0])/2+normal[0]*bend,(a[1]+b[1])/2+normal[1]*bend)
        return tuple(tuple((1-t)**2*a[k]+2*(1-t)*t*c[k]+t*t*b[k] for k in (0,1)) for t in (i/steps for i in range(steps+1)))
    result=[points[0]]
    for i in range(len(points)-1):
        p0,p1,p2,p3=points[max(0,i-1)],points[i],points[i+1],points[min(len(points)-1,i+2)]
        for n in range(1,steps+1):
            t=n/steps
            result.append(tuple(.5*((2*p1[k])+(-p0[k]+p2[k])*t+(2*p0[k]-5*p1[k]+4*p2[k]-p3[k])*t*t+(-p0[k]+3*p1[k]-3*p2[k]+p3[k])*t*t*t) for k in (0,1)))
    return tuple(result)
