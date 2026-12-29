"""Credencial genérica de ByotSales, accesible solo en la cuenta local de Windows."""
import ctypes
from ctypes import wintypes as W
TARGET='RTModa/Oechsle'

def failure(action,code):
    if code==5:
        return OSError('Windows denegó el acceso al almacén de credenciales (código 5). Cierra esta ventana y abre «Abrir ByotSales.cmd» directamente desde el Explorador de Windows con tu usuario habitual. No es necesario ejecutar como administrador. Si el bloqueo continúa, conserva el mensaje para revisar los permisos del equipo.')
    return OSError(action+' Código '+str(code))

class CREDENTIAL(ctypes.Structure):
    _fields_=[('Flags',W.DWORD),('Type',W.DWORD),('TargetName',W.LPWSTR),('Comment',W.LPWSTR),('LastWritten',W.FILETIME),('CredentialBlobSize',W.DWORD),('CredentialBlob',ctypes.POINTER(ctypes.c_ubyte)),('Persist',W.DWORD),('AttributeCount',W.DWORD),('Attributes',ctypes.c_void_p),('TargetAlias',W.LPWSTR),('UserName',W.LPWSTR)]

def api():
    library=ctypes.WinDLL('Advapi32.dll',use_last_error=True)
    library.CredWriteW.argtypes=[ctypes.POINTER(CREDENTIAL),W.DWORD];library.CredWriteW.restype=W.BOOL
    library.CredReadW.argtypes=[W.LPCWSTR,W.DWORD,W.DWORD,ctypes.POINTER(ctypes.POINTER(CREDENTIAL))];library.CredReadW.restype=W.BOOL
    library.CredFree.argtypes=[ctypes.c_void_p];library.CredFree.restype=None
    return library

def guardar(usuario,clave,module_id='general'):
    usuario=usuario.strip()
    if not usuario or not clave:raise ValueError('Completa el correo y la contraseña de Oechsle.')
    payload=clave.encode('utf-16-le')
    if len(payload)>2560:raise ValueError('La contraseña supera el tamaño admitido por Windows.')
    buffer=(ctypes.c_ubyte*len(payload)).from_buffer_copy(payload)
    record=CREDENTIAL();record.Type=1;record.TargetName=TARGET+'/'+module_id;record.Comment='Acceso automático de ByotSales al portal Oechsle';record.UserName=usuario;record.Persist=2;record.CredentialBlobSize=len(payload);record.CredentialBlob=ctypes.cast(buffer,ctypes.POINTER(ctypes.c_ubyte))
    try:
        if not api().CredWriteW(ctypes.byref(record),0):raise failure('Windows no permitió guardar la cuenta.',ctypes.get_last_error())
    finally:ctypes.memset(buffer,0,len(payload))

def leer(module_id='general',legacy=False):
    library=api();pointer=ctypes.POINTER(CREDENTIAL)()
    target=TARGET+'/'+module_id
    ok=library.CredReadW(target,1,0,ctypes.byref(pointer))
    if not ok and legacy and ctypes.get_last_error()==1168:
        ok=library.CredReadW(TARGET,1,0,ctypes.byref(pointer))
    if not ok:
        code=ctypes.get_last_error()
        if code==1168:return None
        raise failure('No se pudo leer la cuenta de ByotSales en Windows.',code)
    try:
        item=pointer.contents
        return {'usuario':item.UserName,'clave':ctypes.string_at(item.CredentialBlob,item.CredentialBlobSize).decode('utf-16-le')}
    finally:library.CredFree(pointer)
