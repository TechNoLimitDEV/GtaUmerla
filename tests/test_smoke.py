import unittest
import numpy as np
from main import effects

class EffectsSmokeTest(unittest.TestCase):
    def test_effects_keep_frame_shape(self):
        frame=np.zeros((64,96,3),dtype=np.uint8)
        out=effects(frame,{"lut":"Vice City","grade":35,"contrast":110,"saturation":120,"bloom":30,"glow":20,"shadow":20,"sharpen":20,"fog":10,"grain":5,"vignette":10},np.random.default_rng(1))
        self.assertEqual(out.shape,frame.shape)
        self.assertEqual(out.dtype,np.uint8)

if __name__=="__main__": unittest.main()
