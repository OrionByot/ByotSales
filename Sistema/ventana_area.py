"""Window placement within each monitor's usable desktop (not full screen)."""
import sys


def work_area(parent):
    """Return left, top, right, bottom in native desktop coordinates."""
    if sys.platform == 'win32':
        try:
            import ctypes as c
            from ctypes import wintypes as wt
            u=c.windll.user32
            class MonitorInfo(c.Structure):
                _fields_=[('cbSize',wt.DWORD),('rcMonitor',wt.RECT),('rcWork',wt.RECT),('dwFlags',wt.DWORD)]
            u.MonitorFromWindow.argtypes=[wt.HWND,wt.DWORD]
            u.MonitorFromWindow.restype=wt.HMONITOR
            u.GetMonitorInfoW.argtypes=[wt.HMONITOR,c.POINTER(MonitorInfo)]
            u.GetMonitorInfoW.restype=wt.BOOL
            h=u.MonitorFromWindow(parent.winfo_toplevel().winfo_id(),2)
            info=MonitorInfo();info.cbSize=c.sizeof(info)
            if h and u.GetMonitorInfoW(h,c.byref(info)):
                r=info.rcWork
                return r.left,r.top,r.right,r.bottom
        except (AttributeError,OSError,ValueError):
            pass
    return 0,0,parent.winfo_screenwidth(),parent.winfo_screenheight()-48


def bounded_geometry(area,width,height,margin=12,chrome=(16,48)):
    l,t,r,b=area
    maxw=max(1,r-l-2*margin-chrome[0]);maxh=max(1,b-t-2*margin-chrome[1])
    w=min(maxw,max(1,int(width)));h=min(maxh,max(1,int(height)))
    x=l+max(0,(r-l-w-chrome[0])//2)
    y=t+max(0,(b-t-h-chrome[1])//2)
    return w,h,x,y


def fit_window(window,parent,width,height,minimum=None):
    """Size client area and center on the parent's monitor without covering taskbar."""
    area=work_area(parent)
    w,h,x,y=bounded_geometry(area,width,height)
    if minimum is not None:
        window.minsize(min(w,minimum[0]),min(h,minimum[1]))
    # Native Tk geometry uses negative coordinates as offsets from the far edge.
    # Set size via Tk; on Windows position via the outer HWND for all monitors.
    window.geometry(f'{w}x{h}+{max(0,x)}+{max(0,y)}')
    if sys.platform == 'win32':
        def place():
            if not window.winfo_exists() or window.state()!='normal':return
            import ctypes as c
            from ctypes import wintypes as wt
            u=c.windll.user32
            u.GetAncestor.argtypes=[wt.HWND,wt.UINT];u.GetAncestor.restype=wt.HWND
            u.SetWindowPos.argtypes=[wt.HWND,wt.HWND,c.c_int,c.c_int,c.c_int,c.c_int,wt.UINT]
            u.SetWindowPos.restype=wt.BOOL
            hwnd=u.GetAncestor(window.winfo_id(),2)
            if hwnd:u.SetWindowPos(hwnd,None,x,y,0,0,0x0001|0x0004|0x0010)
        window.after_idle(place)
    return w,h
