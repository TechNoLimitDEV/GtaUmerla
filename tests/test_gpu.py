from unittest import TestCase
from unittest.mock import patch
import gpu_probe
from main import cuda_driver_supported


class GPUProbeTests(TestCase):
    def test_missing_sensors_are_not_missing_drivers(self):
        cards=gpu_probe.parse_smi("GeForce RTX Laptop, 8192, N/A, 590.44, [N/A], N/A\n")
        self.assertTrue(cuda_driver_supported(cards[0]))
        self.assertEqual(cards[0]["vram_mb"],8192)
        self.assertIsNone(cards[0]["gpu"])

    def test_nvml_partial(self):
        class MockGPU:
            def nvmlSystemGetDriverVersion(self): return "591.15"
            def nvmlDeviceGetCount(self): return 1
            def nvmlDeviceGetHandleByIndex(self,i): return object()
            def nvmlDeviceGetName(self,dev): return "Laptop GPU"
        cards=gpu_probe.read_nvml(MockGPU())
        self.assertEqual(cards[0]["name"],"Laptop GPU")
        self.assertTrue(cuda_driver_supported(cards[0]))
        self.assertIsNone(cards[0]["temp"])

    def test_direct_driver_without_smi(self):
        with patch("gpu_probe.telemetry",return_value=[]), patch("gpu_probe.read_cuda",return_value=[{"api":12090}]), patch("gpu_probe.read_smi") as cli:
            self.assertTrue(cuda_driver_supported(gpu_probe.detect()[0]))
            cli.assert_not_called()

    def test_unavailable_driver(self):
        with patch("gpu_probe.telemetry",return_value=[]), patch("gpu_probe.read_cuda",side_effect=OSError()), patch("gpu_probe.read_smi",return_value=[]):
            self.assertEqual(gpu_probe.detect(),[])
