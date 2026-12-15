"""在后台采样 CPU、内存、GPU 占用率与网络活动。"""
from __future__ import annotations

import ctypes
import re
import threading
import time
from ctypes import wintypes

import psutil
from system_state import OutputMeter, on_ac

NETWORK_START = 256 * 1024  # Bytes per second after the small-packet allowance.
NETWORK_STOP = 128 * 1024
SMALL_PACKET_BYTES = 96    # Give TCP acknowledgements and other short packets less weight.

# ---------- PDH (Performance Data Helper) ----------
_PDH_FMT_DOUBLE = 0x00000200
_PDH_MORE_DATA = 0x800007D2
_PDH_CSTATUS_VALID_DATA = 0
_PDH_CSTATUS_NEW_DATA = 1


class _FmtValue(ctypes.Structure):
    _fields_ = [("CStatus", wintypes.DWORD), ("_pad", wintypes.DWORD),
                ("doubleValue", ctypes.c_double)]


class _FmtItem(ctypes.Structure):
    _fields_ = [("szName", wintypes.LPWSTR), ("FmtValue", _FmtValue)]


class PdhGpu:
    """与任务管理器同口径：同一 GPU 同一引擎 (engine) 上所有进程相加，再取最忙引擎。"""

    PATH = r"\GPU Engine(*)\Utilization Percentage"
    _rx = re.compile(r"luid_(0x[0-9a-fA-F]+_0x[0-9a-fA-F]+).*?eng_(\d+)")

    def __init__(self):
        self.pdh = ctypes.WinDLL("pdh.dll")
        self.query = wintypes.HANDLE()
        self.counter = wintypes.HANDLE()
        if self.pdh.PdhOpenQueryW(None, None, ctypes.byref(self.query)):
            raise OSError("PdhOpenQuery failed")
        add = getattr(self.pdh, "PdhAddEnglishCounterW", None) or self.pdh.PdhAddCounterW
        if add(self.query, self.PATH, None, ctypes.byref(self.counter)):
            raise OSError("PdhAddCounter failed")
        self.pdh.PdhCollectQueryData(self.query)

    def read(self) -> float:
        if self.pdh.PdhCollectQueryData(self.query):
            raise OSError("collect failed")
        size = wintypes.DWORD(0)
        count = wintypes.DWORD(0)
        r = self.pdh.PdhGetFormattedCounterArrayW(
            self.counter, _PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), None)
        if r & 0xFFFFFFFF != _PDH_MORE_DATA:
            return 0.0
        buf = (ctypes.c_byte * size.value)()
        r = self.pdh.PdhGetFormattedCounterArrayW(
            self.counter, _PDH_FMT_DOUBLE, ctypes.byref(size), ctypes.byref(count), buf)
        if r:
            return 0.0
        # A view keeps buf alive without the ownership cycle created by cast.
        items = (_FmtItem * count.value).from_buffer(buf)
        per_engine: dict[tuple[str, str], float] = {}
        for i in range(count.value):
            it = items[i]
            if it.FmtValue.CStatus not in (_PDH_CSTATUS_VALID_DATA, _PDH_CSTATUS_NEW_DATA):
                continue
            m = self._rx.search(it.szName or "")
            key = m.groups() if m else (it.szName, "")
            per_engine[key] = per_engine.get(key, 0.0) + it.FmtValue.doubleValue
        return min(100.0, max(per_engine.values(), default=0.0))


class NvmlGpu:
    def __init__(self):
        import pynvml
        pynvml.nvmlInit()
        self.nv = pynvml
        self.handles = [pynvml.nvmlDeviceGetHandleByIndex(i)
                        for i in range(pynvml.nvmlDeviceGetCount())]
        if not self.handles:
            raise OSError("no NVIDIA GPU")

    def read(self) -> float:
        return float(max(self.nv.nvmlDeviceGetUtilizationRates(h).gpu for h in self.handles))


class Monitor(threading.Thread):
    """后台线程，每秒刷新一次资源占用率和网络状态。"""

    def __init__(self, interval: float = 1.0):
        super().__init__(daemon=True)
        self.interval = interval
        self.cpu = self.mem = self.gpu = 50.0
        self.gpu_source = "none"
        self.network_active = (False, False)  # Download, upload.
        self.network_rates = (0.0, 0.0)
        self.plugged = on_ac()
        self.audio_enabled = True
        self.audio_peak = None
        self.audio_seconds = 0.0
        self.shutdown = threading.Event()
        self._network_counters = {}
        self._network_sampled_at = 0.0
        self._loopback_interfaces: set[str] = set()
        self._gpu = None
        for cls, name in ((PdhGpu, "PDH GPU Engine"), (NvmlGpu, "NVML")):
            try:
                g = cls()
                g.read()
                self._gpu, self.gpu_source = g, name
                break
            except Exception:
                continue
        psutil.cpu_percent(None)

    def _sample_network(self):
        try:
            counters = psutil.net_io_counters(pernic=True, nowrap=False) or {}
        except (OSError, RuntimeError):
            counters = {}
        now = time.monotonic()
        elapsed = now - self._network_sampled_at
        previous = self._network_counters
        self._network_counters = counters
        self._network_sampled_at = now

        if counters.keys() != previous.keys():
            self._loopback_interfaces = {name for name in counters if "loopback" in name.casefold()}
            try:
                self._loopback_interfaces.update(
                    name for name, addresses in psutil.net_if_addrs().items()
                    if any((a.address or "").startswith("127.") or a.address == "::1"
                           for a in addresses)
                )
            except (OSError, RuntimeError):
                pass

        if elapsed <= 0 or not previous:
            self.network_active = (False, False)
            self.network_rates = (0.0, 0.0)
            return

        received = sent = 0
        for name in (counters.keys() & previous.keys()) - self._loopback_interfaces:
            current, last = counters[name], previous[name]
            inbound_packets = max(0, current.packets_recv - last.packets_recv)
            outbound_packets = max(0, current.packets_sent - last.packets_sent)
            received += max(0, current.bytes_recv - last.bytes_recv
                            - SMALL_PACKET_BYTES * inbound_packets)
            sent += max(0, current.bytes_sent - last.bytes_sent
                        - SMALL_PACKET_BYTES * outbound_packets)

        self.network_rates = received / elapsed, sent / elapsed
        self.network_active = tuple(
            rate >= (NETWORK_STOP if active else NETWORK_START)
            for rate, active in zip(self.network_rates, self.network_active)
        )

    def run(self):
        meter = OutputMeter()
        sound_since, heard = None, 0.0
        next_poll = time.monotonic() + self.interval
        psutil.cpu_percent(None)
        self._sample_network()
        try:
            while not self.shutdown.wait(.25 if self.audio_enabled else self.interval):
                now = time.monotonic()
                if self.audio_enabled:
                    self.audio_peak = meter.peak()
                else:
                    meter.close()
                    self.audio_peak = None
                if (self.audio_peak or 0) >= .005:
                    if sound_since is None or now - heard > 1.25:
                        sound_since = now
                    heard = now
                if now - heard > 1.25 or not self.audio_enabled:
                    sound_since = None
                self.audio_seconds = now - sound_since if sound_since is not None else 0.0
                if now < next_poll:
                    continue
                next_poll = now + self.interval
                self._sample_network()
                self.plugged = on_ac()
                try:
                    self.cpu = psutil.cpu_percent(None)
                    self.mem = psutil.virtual_memory().percent
                except Exception:
                    pass
                try:
                    self.gpu = self._gpu.read() if self._gpu is not None else 0.0
                except Exception:
                    self.gpu = 0.0
        finally:
            meter.close()


if __name__ == "__main__":
    m = Monitor()
    m.start()
    print("GPU source:", m.gpu_source)
    for _ in range(5):
        time.sleep(1.1)
        print(f"CPU {m.cpu:5.1f}%  MEM {m.mem:5.1f}%  GPU {m.gpu:5.1f}%")
