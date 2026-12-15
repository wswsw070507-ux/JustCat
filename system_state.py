"""Native, read-only Windows desktop signals. No capture streams or input hooks."""
from __future__ import annotations

import ctypes as ct
import os
import time
import uuid
from ctypes import wintypes as wt

import psutil


class _LastInput(ct.Structure):
    _fields_ = [("size", wt.UINT), ("stamp", wt.DWORD)]


def seconds_idle() -> float | None:
    """Windows ticks wrap about every 49 days. No key codes or text are read."""
    if os.name != "nt":
        return None
    last = _LastInput(ct.sizeof(_LastInput), 0)
    if ct.windll.user32.GetLastInputInfo(ct.byref(last)):
        return ((ct.windll.kernel32.GetTickCount() - last.stamp) & 0xFFFFFFFF) / 1000
    return None


def on_ac() -> bool | None:
    try:
        battery = psutil.sensors_battery()
        return battery.power_plugged if battery is not None else None
    except (AttributeError, OSError, RuntimeError):
        return None


def _guid(value):
    return (ct.c_ubyte * 16).from_buffer_copy(uuid.UUID(value).bytes_le)


_DEVICE_ENUMERATOR = _guid("BCDE0395-E52F-467C-8E3D-C4579291692E")
_IID_ENUMERATOR = _guid("A95664D2-9614-4F35-A746-DE8DB63617E6")
_IID_METER = _guid("C02216F6-8C67-4B5B-9D00-D008E73E0064")
_PTR = ct.c_void_p
_PPTR = ct.POINTER(_PTR)


def _call(obj, slot, types, *args):
    vtable = ct.cast(obj, ct.POINTER(ct.POINTER(_PTR))).contents
    method = ct.WINFUNCTYPE(ct.c_long, _PTR, *types)(vtable[slot])
    rc = method(obj, *args)
    if rc < 0:
        raise OSError(f"Core Audio HRESULT 0x{rc & 0xffffffff:X}")


def _release(obj):
    if obj.value:
        _call(obj, 2, ())
        obj.value = None


class OutputMeter:
    """Peak value on the default eRender output only. Used on one worker thread."""
    def __init__(self):
        self.meter = _PTR()
        self.ole = None
        self.balance_com = False
        self.retry_at = 0.0

    def _open(self):
        if self.ole is None:
            self.ole = ct.OleDLL("ole32")
            self.ole.CoInitializeEx(None, 0)
            self.balance_com = True
        enum, renderer = _PTR(), _PTR()
        try:
            self.ole.CoCreateInstance(ct.byref(_DEVICE_ENUMERATOR), None, 1,
                                      ct.byref(_IID_ENUMERATOR), ct.byref(enum))
            # IMMDeviceEnumerator.GetDefaultAudioEndpoint(eRender, eMultimedia)
            _call(enum, 4, (ct.c_int, ct.c_int, _PPTR), 0, 1, ct.byref(renderer))
            # IMMDevice.Activate(IAudioMeterInformation)
            _call(renderer, 3, (_PTR, wt.DWORD, _PTR, _PPTR), ct.byref(_IID_METER),
                  23, None, ct.byref(self.meter))
        finally:
            _release(renderer)
            _release(enum)

    def peak(self) -> float | None:
        now = time.monotonic()
        if os.name != "nt":
            return None
        try:
            if now >= self.retry_at:
                _release(self.meter)
                self.retry_at = now + 12
                self._open()
            if self.meter.value:
                value = ct.c_float()
                _call(self.meter, 3, (ct.POINTER(ct.c_float),), ct.byref(value))
                return min(1.0, max(0.0, value.value))
        except (OSError, ValueError, AttributeError, ct.ArgumentError):
            _release(self.meter)
        return None

    def close(self):
        _release(self.meter)
        if self.balance_com:
            self.ole.CoUninitialize()
            self.balance_com = False
        self.ole = None
        self.retry_at = 0.0
