"""Open Image Denoise through the copy bundled with bpy."""
import ctypes as C, os, glob, numpy as np
_L = None
def lib():
    global _L
    if _L is None:
        import importlib.util; d = os.path.join(list(importlib.util.find_spec('bpy').submodule_search_locations or [os.path.dirname(importlib.util.find_spec('bpy').origin)])[0], 'lib'); f = glob.glob(os.path.join(d, 'libOpenImageDenoise.so*')) + glob.glob(os.path.join(d, 'libOpenImageDenoise*.dylib')); _L = C.CDLL(f[0], mode=C.RTLD_GLOBAL); P = C.c_void_p
        for n, r, a in (('oidnNewDevice', P, [C.c_int]), ('oidnCommitDevice', None, [P]), ('oidnNewFilter', P, [P, C.c_char_p]), ('oidnSetSharedFilterImage', None, [P, C.c_char_p, P, C.c_int] + [C.c_size_t] * 5), ('oidnSetFilterBool', None, [P, C.c_char_p, C.c_bool]), ('oidnCommitFilter', None, [P]), ('oidnExecuteFilter', None, [P]), ('oidnReleaseFilter', None, [P]), ('oidnGetDeviceError', C.c_int, [P, C.POINTER(C.c_char_p)])): q = getattr(_L, n); q.restype = r; q.argtypes = a
        _L.dev = _L.oidnNewDevice(1); _L.oidnCommitDevice(_L.dev)
    return _L
def denoise(img, kind=b'RT', aux=None):
    """plain HDR filter (Blender's build leaves out the special lightmap weights)"""
    L = lib(); a = np.ascontiguousarray(img, np.float32); o = np.empty_like(a); H, W = a.shape[:2]; f = L.oidnNewFilter(L.dev, kind); keep = [a, o]
    def put(n, m): keep.append(m); L.oidnSetSharedFilterImage(f, n, m.ctypes.data, 3, W, H, 0, 0, 0)
    put(b'color', a)
    for k, v in (aux or {}).items(): put(k.encode(), np.ascontiguousarray(v, np.float32))
    put(b'output', o)
    if kind == b'RT': L.oidnSetFilterBool(f, b'hdr', True)
    L.oidnCommitFilter(f); L.oidnExecuteFilter(f); e = C.c_char_p(); c = L.oidnGetDeviceError(L.dev, C.byref(e)); L.oidnReleaseFilter(f)
    if c: raise RuntimeError(e.value)
    return o
