"""WebGPU SDR pipeline. All device operations belong to the capture thread."""
import struct
import sys

import cv2
import numpy as np

from video_wgsl import SHADER

# Names are stable preset keys. Indices match the switch in video_wgsl.
LOOKS = (
    "Neutral", "Sunset", "Deep Ocean", "Neon Rain", "Palm Film", "Chrome",
    "Noir", "Cyanotype", "Dusk", "Night Vision", "Thermal", "Arcade CRT",
    "Ink", "Poster", "Prism", "Frost", "Bleach", "Amber", "Clarity",
)
PALETTES = ("Natural", "Vice City", "Cinematic", "Night Drive")


def configure_compositor(env, platform=sys.platform):
    """Call before QApplication. Respect user overrides and headless tests."""
    if (platform == "win32" and env.get("QT_QPA_PLATFORM", "windows") == "windows"
            and env.get("GTAUMERLA_RASTER") != "1"):
        env.setdefault("QT_WIDGETS_RHI", "1")
        env.setdefault("QT_WIDGETS_RHI_BACKEND", "d3d12")


def adapters(devices, mode, allow_software=False):
    def priority(adapter):
        info = adapter.info
        return (info["adapter_type"] == "CPU", info["backend_type"] != "D3D12",
                info["adapter_type"] != "DiscreteGPU")
    return sorted((a for a in devices
                   if (mode != "d3d12" or a.info["backend_type"] == "D3D12")
                   and (allow_software or a.info["adapter_type"] != "CPU")), key=priority)


def parameters(opts, tick):
    def level(key, default=0):
        return opts.get(key, default) / 100
    return struct.pack(
        "<16f", PALETTES.index(opts.get("lut", "Natural")), level("grade", 35),
        level("contrast", 100), level("saturation", 100),
        2 ** level("exposure"), level("bloom"), level("glow"), level("shadow"),
        level("sharpen"), level("fog"), level("grain"), level("vignette"),
        LOOKS.index(opts.get("look", "Neutral")), level("mix", 70), tick % 1024, 0,
    )


class VideoGPU:
    def __init__(self, mode="auto", *, allow_software=False):
        import wgpu
        self.wgpu = wgpu
        choices = adapters(wgpu.gpu.enumerate_adapters_sync(), mode, allow_software)
        if not choices:
            raise RuntimeError("No compatible " + ("D3D12" if mode == "d3d12" else "WebGPU") + " adapter")
        self.device = self.size = None
        self.tick = 0
        for adapter in choices:
            try:
                self._open(adapter)
                return
            except Exception as error:
                self.close()
                last_error = error
        raise RuntimeError(str(last_error)) from last_error

    def _open(self, adapter):
        self.backend_name = "WebGPU · " + adapter.info["backend_type"]
        self.gpu_name = adapter.info["device"]
        d = self.device = adapter.request_device_sync()
        shader = d.create_shader_module(code=SHADER)
        self.pipeline = d.create_compute_pipeline(
            layout="auto", compute={"module": shader, "entry_point": "grade_frame"})
        usage = self.wgpu.BufferUsage
        self.params = d.create_buffer(size=64, usage=usage.UNIFORM | usage.COPY_DST)

    def _resize(self, size):
        if self.size:
            self.src.destroy()
            self.dst.destroy()
            self.readback.destroy()
        usage = self.wgpu.TextureUsage
        buffer = self.wgpu.BufferUsage
        d = self.device
        self.src = d.create_texture(size=size, format="rgba8unorm",
                                    usage=usage.TEXTURE_BINDING | usage.COPY_DST)
        self.dst = d.create_texture(size=size, format="rgba8unorm",
                                    usage=usage.STORAGE_BINDING | usage.COPY_SRC)
        # Padding at the end of each row is skipped by the NumPy view below.
        self.stride = (size[0] * 4 + 255) & ~255
        self.readback = d.create_buffer(size=self.stride * size[1],
                                        usage=buffer.MAP_READ | buffer.COPY_DST)
        self.group = d.create_bind_group(
            layout=self.pipeline.get_bind_group_layout(0),
            entries=[
                {"binding": 0, "resource": self.src.create_view()},
                {"binding": 1, "resource": self.dst.create_view()},
                {"binding": 2, "resource": {"buffer": self.params}},
            ])
        self.size = size

    def process(self, frame, opts):
        h, w = frame.shape[:2]
        size = (w, h, 1)
        if self.size != size:
            self._resize(size)
        d = self.device
        d.queue.write_buffer(self.params, 0, parameters(opts, self.tick))
        self.tick += 1
        rgba = cv2.cvtColor(frame, cv2.COLOR_BGR2RGBA)
        d.queue.write_texture({"texture": self.src}, rgba, {"bytes_per_row": w * 4}, size)
        encoder = d.create_command_encoder()
        compute = encoder.begin_compute_pass()
        compute.set_pipeline(self.pipeline)
        compute.set_bind_group(0, self.group)
        compute.dispatch_workgroups((w + 7) // 8, (h + 7) // 8)
        compute.end()
        encoder.copy_texture_to_buffer({"texture": self.dst},
            {"buffer": self.readback, "bytes_per_row": self.stride}, size)
        d.queue.submit([encoder.finish()])
        self.readback.map_sync(self.wgpu.MapMode.READ)
        try:
            data = self.readback.read_mapped(copy=False)
            pixels = np.ndarray((h, w, 4), np.uint8, buffer=data, strides=(self.stride, 4, 1))
            return cv2.cvtColor(pixels, cv2.COLOR_RGBA2BGR)
        finally:
            self.readback.unmap()

    def close(self):
        if self.device:
            self.device.destroy()
            self.device = None


class Renderer:
    """Fall back once per selection. Do not retry driver initialization every frame."""
    def __init__(self):
        self.mode = self.gpu = None
        self.error = ""

    def close(self):
        if self.gpu:
            self.gpu.close()
            self.gpu = None

    def process(self, frame, opts):
        mode = opts.get("renderer", "auto")
        try:
            if self.mode != mode:
                self.close()
                self.mode, self.error = mode, ""
                if mode != "classic":
                    self.gpu = VideoGPU(mode)
            if self.gpu:
                return self.gpu.process(frame, opts)
        except Exception as error:
            self.error = str(error)[:240] or type(error).__name__
            self.close()
        return None
