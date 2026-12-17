import io
import json
import struct
import unittest
from unittest.mock import Mock

import numpy as np
from engine.capture import settings
from obs_projector import draw,packet


class ProjectorTests(unittest.TestCase):
    def test_default_and_custom(self):
        self.assertEqual(settings(dict(device="card"))["res_type"],0)
        values=settings(dict(device="card",resolution="1920×1080",fps=59.94,pixel=4,
                             audio="hdmi",space="2100PQ",buffer=2,flip=True))
        self.assertEqual(values["frame_interval"],166834)
        self.assertEqual(values["resolution"],"1920x1080")
        self.assertEqual(values["color_space"],"2100PQ")
        self.assertTrue(values["use_custom_audio_device"])
        self.assertTrue(values["flip_vertically"])
        with self.assertRaises(ValueError):
            settings(dict(device="bad",resolution="1920x0"))

    def test_frame_and_controls(self):
        data=json.dumps({"status":"ready"}).encode()
        stream=io.BytesIO(struct.pack("<I",len(data))+data+struct.pack("<III",0,1280,720)+bytes(8294400))
        self.assertEqual(packet(stream)["status"],"ready")
        width,height,frame=packet(stream)
        self.assertEqual((width,height,frame.shape),(1280,720,(1080,1920,4)))
        with self.assertRaises(EOFError):
            packet(stream)

    def test_effect_and_compare(self):
        frame=np.zeros((8,8,4),np.uint8)
        gpu=Mock()
        self.assertIs(draw(frame,{},gpu)[0],frame)
        gpu.process.assert_not_called()
        gpu.process.return_value=np.full((8,8,3),105,np.uint8)
        out,_=draw(frame,dict(look="Noir",mix=75,compare=True),gpu)
        self.assertTrue((out[:,:4,:3]==0).all())
        self.assertTrue((out[:,5:,:3]==105).all())
