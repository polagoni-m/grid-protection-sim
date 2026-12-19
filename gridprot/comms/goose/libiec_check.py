"""Independent check of our GOOSE frames with the libiec61850 GOOSE parser.

libiec61850 (MZ Automation, GPLv3) is installed from PyPI as the ``pyiec61850`` wheel, which bundles
the shared library. Its SWIG wrapper does not expose a byte-buffer overload of
``GooseReceiver_handleMessage``, so we call the C API directly with ctypes:

    GooseReceiver_create -> GooseSubscriber_create(gocbRef) -> GooseSubscriber_setListener
    -> GooseReceiver_addSubscriber -> GooseReceiver_handleMessage(frame bytes)

The listener fires only if libiec61850 parsed the frame and matched the gocbRef; we then read back
stNum, sqNum, TAL, confRev, validity and each data-set value through the library's getters.
"""

from __future__ import annotations

import ctypes
import glob
import os


def _load():
    import pyiec61850  # noqa: F401  (locates the wheel)

    base = os.path.dirname(os.path.dirname(pyiec61850.__file__))
    libs = glob.glob(os.path.join(base, "pyiec61850.libs", "libiec61850*.so*"))
    if not libs:
        raise ImportError("libiec61850 shared library not found in the pyiec61850 wheel")
    lib = ctypes.CDLL(libs[0])
    vp = ctypes.c_void_p
    lib.GooseReceiver_create.restype = vp
    lib.GooseSubscriber_create.restype = vp
    lib.GooseSubscriber_create.argtypes = [ctypes.c_char_p, vp]
    lib.GooseReceiver_addSubscriber.argtypes = [vp, vp]
    lib.GooseReceiver_handleMessage.argtypes = [vp, ctypes.c_char_p, ctypes.c_int]
    lib.GooseSubscriber_setListener.argtypes = [vp, vp, vp]
    for fn in ("getStNum", "getSqNum", "getTimeAllowedToLive", "getConfRev"):
        f = getattr(lib, "GooseSubscriber_" + fn)
        f.argtypes = [vp]
        f.restype = ctypes.c_uint32
    lib.GooseSubscriber_isValid.argtypes = [vp]
    lib.GooseSubscriber_isValid.restype = ctypes.c_bool
    lib.GooseSubscriber_getParseError.argtypes = [vp]
    lib.GooseSubscriber_getParseError.restype = ctypes.c_int
    lib.GooseSubscriber_getAppId.argtypes = [vp]
    lib.GooseSubscriber_getAppId.restype = ctypes.c_int32
    lib.GooseSubscriber_getDataSetValues.argtypes = [vp]
    lib.GooseSubscriber_getDataSetValues.restype = vp
    lib.GooseSubscriber_getTimestamp.argtypes = [vp]
    lib.GooseSubscriber_getTimestamp.restype = ctypes.c_uint64
    lib.MmsValue_getArraySize.argtypes = [vp]
    lib.MmsValue_getArraySize.restype = ctypes.c_uint32
    lib.MmsValue_getElement.argtypes = [vp, ctypes.c_int]
    lib.MmsValue_getElement.restype = vp
    lib.MmsValue_getType.argtypes = [vp]
    lib.MmsValue_getType.restype = ctypes.c_int
    lib.MmsValue_getBoolean.argtypes = [vp]
    lib.MmsValue_getBoolean.restype = ctypes.c_bool
    lib.MmsValue_toFloat.argtypes = [vp]
    lib.MmsValue_toFloat.restype = ctypes.c_float
    lib.MmsValue_toInt32.argtypes = [vp]
    lib.MmsValue_toInt32.restype = ctypes.c_int32
    lib.MmsValue_getBitStringAsInteger.argtypes = [vp]
    lib.MmsValue_getBitStringAsInteger.restype = ctypes.c_uint32
    lib.MmsValue_getBitStringSize.argtypes = [vp]
    lib.MmsValue_getBitStringSize.restype = ctypes.c_int
    return lib


# MmsType enum (libiec61850 mms_common.h)
MMS_BOOLEAN, MMS_BIT_STRING, MMS_INTEGER, MMS_UNSIGNED, MMS_FLOAT = 2, 3, 4, 5, 6

LISTENER = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p)


def libiec_decode(frame: bytes, gocb_ref: str) -> dict | None:
    """Parse one frame with libiec61850; returns decoded fields or None if it was not accepted."""
    lib = _load()
    rx = lib.GooseReceiver_create()
    sub = lib.GooseSubscriber_create(gocb_ref.encode("ascii"), None)
    got: dict = {}

    def cb(subscriber, _param):
        got["stNum"] = lib.GooseSubscriber_getStNum(subscriber)
        got["sqNum"] = lib.GooseSubscriber_getSqNum(subscriber)
        got["tal_ms"] = lib.GooseSubscriber_getTimeAllowedToLive(subscriber)
        got["confRev"] = lib.GooseSubscriber_getConfRev(subscriber)
        got["valid"] = lib.GooseSubscriber_isValid(subscriber)
        got["parse_error"] = lib.GooseSubscriber_getParseError(subscriber)
        got["appid"] = lib.GooseSubscriber_getAppId(subscriber)
        got["t_ms"] = lib.GooseSubscriber_getTimestamp(subscriber)
        vals = lib.GooseSubscriber_getDataSetValues(subscriber)
        out = []
        if vals:
            for k in range(lib.MmsValue_getArraySize(vals)):
                e = lib.MmsValue_getElement(vals, k)
                ty = lib.MmsValue_getType(e)
                if ty == MMS_BOOLEAN:
                    out.append(bool(lib.MmsValue_getBoolean(e)))
                elif ty == MMS_FLOAT:
                    out.append(float(lib.MmsValue_toFloat(e)))
                elif ty in (MMS_INTEGER, MMS_UNSIGNED):
                    out.append(int(lib.MmsValue_toInt32(e)))
                elif ty == MMS_BIT_STRING:
                    out.append(("bits", lib.MmsValue_getBitStringSize(e), lib.MmsValue_getBitStringAsInteger(e)))
                else:
                    out.append(("type", ty))
        got["data"] = out

    cfn = LISTENER(cb)
    lib.GooseSubscriber_setListener(sub, ctypes.cast(cfn, ctypes.c_void_p), None)
    lib.GooseReceiver_addSubscriber(rx, sub)
    lib.GooseReceiver_handleMessage(rx, frame, len(frame))
    # receiver/subscriber are tiny and freed at process exit (GooseReceiver_destroy also frees subscribers)
    return got or None
