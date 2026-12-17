import unittest
import numpy as np
from main import effects, AdaptiveQualityController, summarize_hud_text, NvidiaPerformanceEngine

class EffectsSmokeTest(unittest.TestCase):
    def test_effects_keep_frame_shape(self):
        frame=np.zeros((64,96,3),dtype=np.uint8)
        out=effects(frame,{"lut":"Vice City","grade":35,"contrast":110,"saturation":120,"bloom":30,"glow":20,"shadow":20,"sharpen":20,"fog":10,"grain":5,"vignette":10},np.random.default_rng(1))
        self.assertEqual(out.shape,frame.shape)
        self.assertEqual(out.dtype,np.uint8)

    def test_engine_has_safe_cpu_or_cuda_path(self):
        engine=NvidiaPerformanceEngine()
        frame=np.full((48,64,3),96,dtype=np.uint8)
        out=engine.process(frame,{"lut":"Natural","contrast":100,"saturation":100},np.random.default_rng(2))
        self.assertEqual(out.shape,frame.shape)
        self.assertEqual(out.dtype,np.uint8)

    def test_adaptive_quality_reduces_expensive_effects(self):
        controller=AdaptiveQualityController()
        opts={"grain":20,"fog":30,"bloom":80,"glow":60,"sharpen":50,"shadow":40}
        controller.level=2
        effective=controller.apply(opts)
        self.assertEqual(effective["grain"],0)
        self.assertEqual(effective["fog"],0)
        self.assertLess(effective["bloom"],opts["bloom"])
        self.assertLess(effective["glow"],opts["glow"])

    def test_adaptive_quality_resets_when_disabled(self):
        controller=AdaptiveQualityController()
        controller.level=3
        self.assertEqual(controller.observe(40,16.67,False),0)

    def test_hud_detects_possible_objective_text(self):
        result=summarize_hud_text("MISSION OBJECTIVE\nGo to the safehouse")
        self.assertIn("POSSIBLE OBJECTIVE / ВОЗМОЖНАЯ ЦЕЛЬ",result)
        self.assertIn("safehouse",result)
        self.assertIn("\n",result)

    def test_hud_handles_empty_ocr(self):
        self.assertIn("текст пока не распознан",summarize_hud_text(""))

if __name__=="__main__":
    unittest.main()
