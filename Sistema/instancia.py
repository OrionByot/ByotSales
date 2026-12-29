"""Una instancia de ByotSales por sesión de Windows, incluso entre carpetas."""
import ctypes
import sys
import os
from modulos_rtmoda import seleccionado
from ctypes import wintypes

class SingleInstance:
    def __init__(self):
        self.kernel=ctypes.WinDLL('kernel32',use_last_error=True)
        self.kernel.CreateMutexW.argtypes=[ctypes.c_void_p,wintypes.BOOL,wintypes.LPCWSTR]
        self.kernel.CreateMutexW.restype=wintypes.HANDLE
        self.kernel.CloseHandle.argtypes=[wintypes.HANDLE]
        self.handle=self.kernel.CreateMutexW(None,False,r'Local\ByotSales.Piloto.Unica' if os.environ.get('BYOTSALES_PILOT')=='1' else r'Local\RTModa.V2.Unica')
        error=ctypes.get_last_error()
        if not self.handle:raise ctypes.WinError(error)
        self.acquired=error!=183
    def close(self):
        if self.handle:self.kernel.CloseHandle(self.handle);self.handle=None

def activate_existing():
    user=ctypes.WinDLL('user32',use_last_error=True)
    callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user.GetWindowTextW.argtypes=[wintypes.HWND,wintypes.LPWSTR,ctypes.c_int]
    user.IsWindowVisible.argtypes=[wintypes.HWND]
    user.IsIconic.argtypes=[wintypes.HWND]
    user.ShowWindow.argtypes=[wintypes.HWND,ctypes.c_int]
    user.SetForegroundWindow.argtypes=[wintypes.HWND]
    user.EnumWindows.argtypes=[callback_type,wintypes.LPARAM]
    @callback_type
    def visit(hwnd,_):
        title=ctypes.create_unicode_buffer(512)
        user.GetWindowTextW(hwnd,title,512)
        if user.IsWindowVisible(hwnd) and title.value.startswith('ByotSales Piloto - ' if os.environ.get('BYOTSALES_PILOT')=='1' else 'ByotSales - '):
            if user.IsIconic(hwnd):user.ShowWindow(hwnd,9)
            user.SetForegroundWindow(hwnd)
            return False
        return True
    user.EnumWindows(visit,0)
