import unittest

import cv2
import numpy as np

from framegen import FrameBudget, Interpolator


class FrameBudgetTests(unittest.TestCase):
    def setUp(self):
        self.budget = FrameBudget()

    def choose(self, mode="auto", cap=60, fps=30, processing=.001,
               now=10.0, gap=1/30, disabled=None):
        return self.budget.choose(mode, cap, fps, processing, now, gap, disabled)

    def test_paces_one_midpoint(self):
        decision = self.choose()
        self.assertEqual(decision.mode, "pan")
        self.assertAlmostEqual(decision.delay, 1/60)
        self.assertEqual(self.choose(cap=120, fps=60, gap=1/60).mode, "pan")

    def test_only_synthetic_frames_are_subject_to_ceiling(self):
        self.assertIsNone(self.choose(fps=60, gap=1/60).mode)
        self.assertIsNone(self.choose(fps=0).mode)
        self.assertIsNone(self.choose(fps=float("nan")).mode)

    def test_low_latency_external_and_cadence_checks(self):
        self.assertIsNone(self.choose(mode="off").mode)
        self.assertIsNone(self.choose(gap=None).mode)
        self.assertIsNone(self.choose(gap=.15).mode)
        self.assertEqual(self.choose(disabled="External").status, "External")

    def test_auto_falls_back_to_blend_and_obeys_cooldown(self):
        self.budget.observe_cost("pan", .006, .010, 10.0)
        self.assertEqual(self.choose(processing=.008).mode, "blend")
        self.budget.observe_cost("blend", .013, .010, 10.0)
        self.assertEqual(self.choose(now=10.5).status, "Paused: frame budget")
        self.assertEqual(self.choose(now=11.1).mode, "pan")

    def test_rolling_ceiling_leaves_space_for_the_next_real_frame(self):
        for i in range(59):
            self.budget.record_output(9.01 + i / 60)
        self.assertEqual(self.choose().status, "Paused: output ceiling")
        self.assertIsNotNone(self.choose(now=10.05).mode)


class InterpolatorTests(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(42)
        self.frame = rng.integers(30, 200, (108, 192, 3), dtype=np.uint8)
        self.engine = Interpolator()

    def moved(self, dx):
        return cv2.warpAffine(self.frame, np.float32(((1, 0, dx), (0, 1, 0))),
                              (192, 108), borderMode=cv2.BORDER_REPLICATE)

    def midpoint(self, mode):
        self.engine.update(self.frame, None)
        return self.engine.update(self.moved(6), mode)

    def test_blend_math_and_input_integrity(self):
        old = self.frame.copy()
        midpoint, status = self.midpoint("blend")
        self.assertEqual(status, "Blend")
        np.testing.assert_array_equal(midpoint, cv2.addWeighted(old, .5, self.moved(6), .5, 0))
        np.testing.assert_array_equal(self.frame, old)

    def test_pan_moves_texture_to_midpoint_rather_than_double_imaging(self):
        midpoint, status = self.midpoint("pan")
        self.assertEqual(status, "Pan")
        error = np.mean(cv2.absdiff(midpoint[:, 12:-12], self.moved(3)[:, 12:-12]))
        self.assertLess(float(error), 17.0)

    def test_flow_is_valid_and_distinct_from_blend(self):
        midpoint, status = self.midpoint("flow")
        self.assertIn("Flow", status)
        self.assertEqual(midpoint.shape, self.frame.shape)
        self.assertEqual(midpoint.dtype, np.uint8)
        self.assertGreater(float(np.mean(cv2.absdiff(midpoint,
            cv2.addWeighted(self.frame, .5, self.moved(6), .5, 0)))), 12.0)

    def test_large_source_proxy_preserves_static_and_detects_chroma_cut(self):
        blue = np.full((1080, 1920, 3), (255, 0, 0), np.uint8)
        green = np.full_like(blue, (0, 50, 0))  # similar Rec. 601 luma
        self.engine.update(blue, None)
        self.assertEqual(self.engine.update(blue.copy(), "pan"), (None, "No motion"))
        self.assertEqual(self.engine.update(green, "pan"), (None, "Scene cut"))

    def test_pan_proxy_keeps_source_shape_and_midpoint_at_1080p(self):
        a = cv2.resize(self.frame, (1920, 1080), interpolation=cv2.INTER_LINEAR)
        b = np.roll(a, 40, axis=1)
        self.engine.update(a, None)
        midpoint, status = self.engine.update(b, "pan")
        self.assertEqual(status, "Pan")
        self.assertEqual(midpoint.shape, a.shape)
        expected = np.roll(a, 20, axis=1)
        error = np.mean(cv2.absdiff(midpoint[:, 100:-100], expected[:, 100:-100]))
        self.assertLess(float(error), 14.0)

    def test_scene_cut_duplicate_reset_and_size_changes(self):
        dark = np.zeros_like(self.frame)
        bright = np.full_like(self.frame, 255)
        self.engine.update(dark, None)
        self.assertEqual(self.engine.update(dark.copy(), "blend"), (None, "No motion"))
        self.assertEqual(self.engine.update(bright, "flow"), (None, "Scene cut"))
        self.assertIsNone(self.engine.update(bright[:54], "blend")[0])
        self.engine.reset()
        self.assertIsNone(self.engine.update(dark, "pan")[0])


class PresenterPacingTests(unittest.TestCase):
    """Drive the real Presenter loop, substituting only its Windows host and time."""

    def make_frames(self):
        template = np.random.default_rng(42).integers(
            20, 200, (108, 192, 3), dtype=np.uint8
        )
        return [np.roll(template, index * 6, axis=1) for index in range(6)]

    def play(self, mode, timeline, dark_at=(), processing=0.0, cap=60, rate=30,
             mailbox_latency=0.0):
        from unittest.mock import patch
        from output import Presenter

        frames = self.make_frames()[:len(timeline)]
        clock = [0.0]
        next_tick = [None]
        events = []
        presenter = Presenter(mode, "", frames[0], rate, max_fps=cap, captured_at=0)
        presenter._rates_start = 0

        def now():
            instant = clock[0]
            if next_tick[0] is not None:
                clock[0] = max(clock[0], next_tick[0])
                next_tick[0] = None
            return instant

        def wait(delay):
            clock[0] += delay
            return False

        def send(frame, *_):
            real = next((i for i, original in enumerate(frames) if frame is original), None)
            events.append((real, clock[0]))
            if real is not None:
                if real + 1 == len(frames):
                    presenter.cancel()
                else:
                    next_tick[0] = timeline[real + 1] + mailbox_latency
                    presenter.submit(frames[real + 1], rate,
                                     captured_at=timeline[real + 1],
                                     dark=(real + 1 in dark_at))
            return 1

        original_update = Interpolator.update

        def interpolate(self, frame, selected):
            if selected is not None:
                clock[0] += processing
            return original_update(self, frame, selected)

        with (patch("output.time.monotonic", now),
              patch("output.subprocess.Popen"), patch.object(presenter, "receive", return_value=0),
              patch.object(presenter, "send", send), patch.object(presenter.stopping, "wait", wait),
              patch.object(Interpolator, "update", interpolate)):
            presenter.stream(mode, "", frames[0].shape[:2])
        return events, presenter

    def test_orders_midpoint_and_delivers_both_without_stretching_the_source(self):
        events, presenter = self.play("blend", [0.0, 1/30, 2/30])
        self.assertEqual([real for real, _ in events], [0, None, 1, None, 2])
        self.assertAlmostEqual(events[1][1], 1/30)
        self.assertAlmostEqual(events[2][1], 1/30 + 1/60)
        self.assertAlmostEqual(events[3][1], 2/30)
        self.assertAlmostEqual(events[4][1], 2/30 + 1/60)
        self.assertEqual((presenter._delivered, presenter._generated), (3, 2))
        presenter._update_rates(1.0)
        self.assertEqual((presenter.source_fps, presenter.synth_fps), (3.0, 2.0))

    def test_off_and_high_source_rate_do_not_delay_or_drop_real_frames(self):
        timeline = [0.0, 1/90, 2/90]
        for mode in ("off", "auto"):
            events, _ = self.play(mode, timeline, rate=90)
            self.assertEqual(events, list(enumerate(timeline)))

    def test_skips_long_gaps_and_dark_never_blends_into_restored_signal(self):
        events, _ = self.play("blend", [0.0, 1/30, .25, .25+1/30, .25+2/30, .25+3/30],
                              dark_at=(3,))
        self.assertEqual([real for real, _ in events], [0, None, 1, 2, 3, 4, None, 5])

    def test_does_not_send_an_intermediate_after_the_deadline(self):
        events, presenter = self.play("flow", [0.0, 1/30, 2/30], processing=.021)
        self.assertEqual([real for real, _ in events], [0, 1, 2])
        self.assertEqual(presenter._generated, 0)

    def test_old_mailbox_frames_bypass_interpolation(self):
        events, presenter = self.play("blend", [0.0, 1/30, 2/30], mailbox_latency=.040)
        self.assertEqual([real for real, _ in events], [0, 1, 2])
        self.assertEqual(presenter._generated, 0)


if __name__ == "__main__":
    unittest.main()
