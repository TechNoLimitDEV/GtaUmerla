"""Probe NVIDIA independently of optional sensors and the CuPy installation."""
import csv
import ctypes
from functools import lru_cache
import os
from pathlib import Path
import shutil
import subprocess


def optional(call,default=None):
    try:
        return call()
    except Exception:
        return default


@lru_cache(maxsize=1)
def nvml():
    import pynvml
    pynvml.nvmlInit()
    return pynvml


def read_nvml(api):
    driver=optional(api.nvmlSystemGetDriverVersion,"")
    version=optional(lambda:api.nvmlSystemGetCudaDriverVersion_v2(),0)
    result=[]
    for i in range(api.nvmlDeviceGetCount()):
        device=optional(lambda:api.nvmlDeviceGetHandleByIndex(i))
        if device is None:
            continue
        memory=optional(lambda:api.nvmlDeviceGetMemoryInfo(device))
        result.append(dict(name=optional(lambda:api.nvmlDeviceGetName(device),"NVIDIA"),
            driver=driver,api=version,source="NVML",
            vram_mb=memory.total//1048576 if memory else 0,
            used_mb=memory.used//1048576 if memory else 0,
            gpu=optional(lambda:api.nvmlDeviceGetUtilizationRates(device).gpu),
            temp=optional(lambda:api.nvmlDeviceGetTemperature(device,api.NVML_TEMPERATURE_GPU))))
    return result


def read_cuda():
    lib=ctypes.WinDLL("nvcuda.dll",winmode=0x800)
    count=ctypes.c_int()
    version=ctypes.c_int()
    if lib.cuInit(0) or lib.cuDeviceGetCount(ctypes.byref(count)):
        return []
    lib.cuDriverGetVersion(ctypes.byref(version))
    result=[]
    for i in range(count.value):
        device=ctypes.c_int()
        if lib.cuDeviceGet(ctypes.byref(device),i):
            continue
        name=ctypes.create_string_buffer(256)
        size=ctypes.c_size_t()
        lib.cuDeviceGetName(name,len(name),device)
        lib.cuDeviceTotalMem_v2(ctypes.byref(size),device)
        result.append(dict(name=name.value.decode(errors="replace") or "NVIDIA",driver="",
                           api=version.value,vram_mb=size.value//1048576,source="CUDA Driver"))
    return result


def parse_smi(text):
    result=[]
    for fields in csv.reader(text.splitlines(),skipinitialspace=True):
        if len(fields)<4 or not fields[0].strip():
            continue
        def value(i,default=None):
            return optional(lambda:int(float(fields[i])),default)
        result.append(dict(name=fields[0],vram_mb=value(1,0),used_mb=value(2),
                           driver=fields[3].strip(),gpu=value(4),temp=value(5),source="NVIDIA SMI"))
    return result


def read_smi():
    paths=[Path(os.environ.get("SystemRoot",r"C:\Windows"))/"System32/nvidia-smi.exe",
           Path(os.environ.get("ProgramFiles",r"C:\Program Files"))/"NVIDIA Corporation/NVSMI/nvidia-smi.exe"]
    exe=next((str(p) for p in paths if p.is_file()),None) or shutil.which("nvidia-smi")
    if not exe:
        return []
    out=subprocess.run([exe,"--query-gpu=name,memory.total,memory.used,driver_version,utilization.gpu,temperature.gpu",
                        "--format=csv,noheader,nounits"],capture_output=True,check=True,text=True,
                       timeout=5,creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    return parse_smi(out.stdout)


def telemetry():
    return optional(lambda:read_nvml(nvml()),[])


def detect():
    return telemetry() or optional(read_cuda,[]) or optional(read_smi,[])
