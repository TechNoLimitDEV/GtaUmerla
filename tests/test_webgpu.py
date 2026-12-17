import os
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import numpy as np

from miami_gpu import LOOKS, Renderer, VideoGPU, adapters, configure_compositor


class RendererTest(unittest.TestCase):
    def test_adapter_selection(self):
        def device(backend, kind):
            return SimpleNamespace(info={"backend_type":backend, "adapter_type":kind})
        vk = device("Vulkan", "DiscreteGPU")
        warp = device("D3D12", "CPU")
        dx = device("D3D12", "IntegratedGPU")
        self.assertEqual(adapters([vk,warp,dx],"auto"),[dx,vk])
        self.assertEqual(adapters([vk,warp],"d3d12"),[])
        self.assertEqual(adapters([vk,warp,dx],"d3d12"),[dx])

    def test_compositor_override(self):
        options = {}
        configure_compositor(options, "win32")
        self.assertEqual(options,{"QT_WIDGETS_RHI":"1","QT_WIDGETS_RHI_BACKEND":"d3d12"})
        for env in ({"GTAUMERLA_RASTER":"1"},{"QT_QPA_PLATFORM":"offscreen"}):
            configure_compositor(env, "win32")
            self.assertNotIn("QT_WIDGETS_RHI",env)

    def test_device_loss_retries_only_on_selection_change(self):
        renderer = Renderer()
        with patch("miami_gpu.VideoGPU") as factory:
            factory.return_value.process.side_effect = RuntimeError("lost")
            for _ in range(3):
                self.assertIsNone(renderer.process(None,{}))
            self.assertEqual(renderer.error,"lost")
            factory.assert_called_once()
            factory.return_value.close.assert_called_once()
            renderer.process(None,{"renderer":"classic"})
            self.assertFalse(renderer.error)
            renderer.process(None,{"renderer":"d3d12"})
            self.assertEqual(factory.call_count,2)

    def test_saturation_zero_preserves_luminance(self):
        from main import effects
        image = np.full((6,9,3),(70,135,211),np.uint8)
        result = effects(image,{"saturation":0},None)
        self.assertTrue(np.all(result==result[0,0,0]))
        self.assertGreater(result[0,0,0],100)

    @unittest.skipUnless(os.environ.get("TEST_WEBGPU"), "Set TEST_WEBGPU=1 to run native WGSL")
    def test_shader_pixels_and_resize(self):
        gpu = VideoGPU(allow_software=True)
        try:
            rng = np.random.default_rng(42)
            frame = rng.integers(0,256,(65,111,3),dtype=np.uint8)
            np.testing.assert_array_equal(frame,gpu.process(frame,{}))
            results = set()
            for look in LOOKS:
                result = gpu.process(frame,{"look":look})
                self.assertEqual(result.shape,frame.shape)
                results.add(result.tobytes())
                np.testing.assert_array_equal(frame,gpu.process(frame,{"look":look,"mix":0}))
            self.assertEqual(len(results),len(LOOKS))
            small = frame[:17,:23].copy()
            grey = gpu.process(small,{"saturation":0})
            np.testing.assert_array_equal(grey[:,:,0],grey[:,:,2])
            np.testing.assert_array_equal(small,gpu.process(small,{}))
        finally:
            gpu.close()
