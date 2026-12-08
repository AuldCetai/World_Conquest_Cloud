"""Measurement helpers; no speed claim is inferred from a partial prototype."""
import ctypes
from ctypes import wintypes
import platform,statistics

def memory():
    if platform.system()!='Windows':return None
    size=ctypes.c_size_t
    class Counters(ctypes.Structure):
        _fields_=[('cb',wintypes.DWORD),('faults',wintypes.DWORD),
                  ('peak_working',size),('working',size),('peak_pool_paged',size),
                  ('pool_paged',size),('peak_pool_nonpaged',size),('pool_nonpaged',size),
                  ('pagefile',size),('peak_pagefile',size),('private',size)]
    counter=Counters();counter.cb=ctypes.sizeof(counter)
    kernel=ctypes.windll.kernel32;kernel.GetCurrentProcess.restype=wintypes.HANDLE
    query=ctypes.windll.psapi.GetProcessMemoryInfo
    query.argtypes=[wintypes.HANDLE,ctypes.c_void_p,wintypes.DWORD]
    if not query(kernel.GetCurrentProcess(),ctypes.byref(counter),counter.cb):return None
    return dict(working_bytes=counter.working,peak_working_bytes=counter.peak_working,private_bytes=counter.private)

def describe(values):
    ordered=sorted(values);position=(len(ordered)-1)*.95
    lo=int(position);hi=min(lo+1,len(ordered)-1)
    return dict(n=len(values),median_ms=statistics.median(values),mean_ms=statistics.mean(values),
                p95_ms=ordered[lo]+(ordered[hi]-ordered[lo])*(position-lo),max_ms=max(values))
