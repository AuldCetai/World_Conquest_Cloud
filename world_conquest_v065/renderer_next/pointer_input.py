"""Mouse modifiers survive embedding/focus changes and early key release."""
from functools import lru_cache
import sys
@lru_cache(maxsize=1)
def native_key_reader():
    if sys.platform!='win32':return None
    import ctypes
    api=ctypes.WinDLL('user32',use_last_error=True)
    api.GetAsyncKeyState.argtypes=[ctypes.c_int];api.GetAsyncKeyState.restype=ctypes.c_short
    return api.GetAsyncKeyState
def modifiers(value,shift_mask,ctrl_mask,reader=None):
    reader=native_key_reader() if reader is None else reader
    return (bool(value&shift_mask) or bool(reader and reader(0x10)&0x8000),
            bool(value&ctrl_mask) or bool(reader and reader(0x11)&0x8000))
def release_modifiers(press,current):return tuple(a or b for a,b in zip(press,current))

def install_native_mouse_modifiers(window,shift_mask,ctrl_mask):
    """Pyglet Win32 discards WM_MOUSE wParam modifier bits. Preserve them before
    its existing handler queues the public mouse event. Keep its capture, DPI,
    coordinate and dispatch behavior; restore the keyboard reader after each call.
    This integration is confined to the existing Windows embedding boundary.
    """
    handlers=getattr(window,'_view_event_handlers',None)
    if not isinstance(handlers,dict) or not hasattr(window,'_get_modifiers'):return False
    if getattr(window,'_wc_mouse_modifiers',False):return True
    def wrap(handler):
        def dispatch(message,state,position):
            original=window._get_modifiers
            bits=(shift_mask if state&0x0004 else 0)|(ctrl_mask if state&0x0008 else 0)
            window._get_modifiers=lambda:original()|bits
            try:return handler(message,state,position)
            finally:window._get_modifiers=original
        return dispatch
    for message in (0x200,0x201,0x202,0x204,0x205):
        if message in handlers:handlers[message]=wrap(handlers[message])
    window._wc_mouse_modifiers=True
    return True
