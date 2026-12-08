"""Observational frame timing with explicit callback boundaries and no Tk import."""
from time import perf_counter

def measure_frame(draw,idle,present,clock=perf_counter):
    start=clock()
    draw();drawn=clock()
    idle();flushed=clock()
    present();finished=clock()
    return dict(draw_ms=(drawn-start)*1000,idle_ms=(flushed-drawn)*1000,
                present_ms=(finished-flushed)*1000,total_ms=(finished-start)*1000)
