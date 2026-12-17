import unittest
import numpy as np
from studio_engine import restore, scan_hud
from main import AdaptiveQualityController


class StudioTests(unittest.TestCase):
    def test_noise_and_bypass(self):
        rng = np.random.default_rng(11)
        y = rng.normal(110,8,(160,240,1)).astype(np.uint8)
        image = np.repeat(y,3,axis=2)
        self.assertIs(restore(image,0),image)
        output=restore(image,100)
        self.assertEqual(output.dtype,image.dtype)
        self.assertEqual(output.shape,image.shape)
        self.assertLess(output.std(),image.std()*.85)
        self.assertLess(abs(output.mean()-image.mean()),1)

    def test_flat_areas(self):
        for level in (0,128,255):
            image=np.full((80,120,3),level,np.uint8)
            np.testing.assert_array_equal(image,restore(image,100))

    def test_load_shedding(self):
        c=AdaptiveQualityController()
        opts={"neural":55}
        for _ in range(200):
            c.observe(40,16.67)
        self.assertEqual(c.apply(opts)["neural"],0)
        self.assertEqual(opts["neural"],55)
        for _ in range(1100):
            c.observe(5,16.67)
        self.assertEqual(c.apply(opts)["neural"],55)

    def test_hud_filter(self):
        class Fake:
            class Output:
                DICT="dict"
            @staticmethod
            def image_to_data(*args,**kwargs):
                return dict(text=["Follow","the","car","?!","Hello"],conf=[99,81,90,3,77],
                            block_num=[1]*5,par_num=[1]*5,line_num=[1,1,1,1,2])
        self.assertEqual(scan_hud(Fake,np.zeros((240,320,3),np.uint8),"eng","","auto"),
                         ["Follow the car","Hello"])
