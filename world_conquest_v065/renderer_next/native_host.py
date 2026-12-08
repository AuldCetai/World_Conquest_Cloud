"""Embed the retained Windows GL surface; no framebuffer copies through Tk."""
import ctypes,sys
from ctypes import wintypes

class NativeHost:
    def __init__(self,window,parent):
        if sys.platform!='win32':raise RuntimeError('Embedded map currently requires Windows')
        self.window=window;self.parent=int(parent);self.hwnd=int(window._hwnd)
        from pyglet.window import key
        from .pointer_input import install_native_mouse_modifiers
        install_native_mouse_modifiers(window,key.MOD_SHIFT,key.MOD_CTRL)
        self.api=ctypes.WinDLL('user32',use_last_error=True)
        self.api.SetParent.argtypes=[wintypes.HWND,wintypes.HWND];self.api.SetParent.restype=wintypes.HWND
        self.api.GetClientRect.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.RECT)]
        self.api.IsWindow.argtypes=[wintypes.HWND]
        self.api.SetWindowPos.argtypes=[wintypes.HWND,wintypes.HWND,ctypes.c_int,ctypes.c_int,ctypes.c_int,ctypes.c_int,wintypes.UINT]
        self.api.GetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int];self.api.GetWindowLongW.restype=ctypes.c_long
        self.api.SetWindowLongW.argtypes=[wintypes.HWND,ctypes.c_int,ctypes.c_long]
        if not self.api.IsWindow(self.parent):raise RuntimeError('Map host no longer exists')
        style=self.api.GetWindowLongW(self.hwnd,-16)
        style=(style & ~0x80CF0000)|0x40000000|0x04000000|0x02000000
        self.api.SetWindowLongW(self.hwnd,-16,ctypes.c_long(style))
        ctypes.set_last_error(0);old=self.api.SetParent(self.hwnd,self.parent)
        if not old and ctypes.get_last_error():raise ctypes.WinError(ctypes.get_last_error())
        self.size=None;self.sync()
    def sync(self):
        if not self.api.IsWindow(self.parent):return False
        rect=wintypes.RECT()
        if not self.api.GetClientRect(self.parent,ctypes.byref(rect)):return False
        size=(max(1,rect.right),max(1,rect.bottom))
        if size!=self.size:
            self.api.SetWindowPos(self.hwnd,None,0,0,*size,0x0040|0x0020|0x0004|0x0010)
            self.size=size;self.window.invalid=True
        return True
