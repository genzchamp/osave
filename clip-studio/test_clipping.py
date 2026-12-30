import unittest

from clipping import ass_time, make_captions, suggest_clips, valid_interval, suggest_montage, valid_montage, visual_moments, valid_settings, plan_montage, plan_visual_montage


class ClippingTests(unittest.TestCase):
    def test_settings_and_targeted_plan(self):
        self.assertTrue(valid_settings(30, 3))
        self.assertFalse(valid_settings(121, 3))
        self.assertFalse(valid_settings(30, 7))
        self.assertFalse(valid_settings(float('nan'), 3))
        segments = [{"start": i*20, "end": i*20+10,
                     "text": "Camera battery performance improves with better screen brightness."}
                    for i in range(4)]
        result = plan_montage(segments, 80, 30, 3)
        self.assertEqual(len(result), 3)
        self.assertAlmostEqual(sum(m['end']-m['start'] for m in result), 30)
        self.assertTrue(valid_montage(result, 80))

    def test_visual_plan_uses_requested_length_and_count(self):
        result = plan_visual_montage([10, 40, 70, 100], 120, 60, 3)
        self.assertEqual(len(result), 3)
        self.assertAlmostEqual(sum(m['end']-m['start'] for m in result), 60)
        self.assertTrue(valid_montage(result, 120))

    def test_visual_moments_are_separated(self):
        result = visual_moments([1, 3, 20, 40], 50)
        self.assertEqual(len(result), 3)
        self.assertTrue(valid_montage(result, 50))
        self.assertEqual(visual_moments([1], 10), [])

    def test_montage_finds_separated_related_moments(self):
        segments = [
            {"start": 0, "end": 6, "text": "Camera battery life improves with lower screen brightness."},
            {"start": 15, "end": 20, "text": "The kitchen table needs a fresh coat of paint."},
            {"start": 45, "end": 51, "text": "Camera battery life also depends on screen brightness settings."},
        ]
        result = suggest_montage(segments, 60)
        self.assertEqual([m["start"] for m in result], [0, 45])

    def test_montage_rejects_overlap_and_invalid_bounds(self):
        self.assertTrue(valid_montage([{"start": 0, "end": 5}, {"start": 20, "end": 25}], 30))
        self.assertFalse(valid_montage([{"start": 0, "end": 5}, {"start": 4, "end": 8}], 30))
        self.assertFalse(valid_montage([{"start": 0, "end": 5}, {"start": 20, "end": 35}], 30))
        self.assertFalse(valid_montage([{"start": 0, "end": 5}], 30))

    def test_time(self):
        self.assertEqual(ass_time(61.25), "0:01:01.25")
        self.assertEqual(ass_time(-2), "0:00:00.00")

    def test_intervals(self):
        self.assertTrue(valid_interval(2, 32, 40))
        self.assertFalse(valid_interval(32, 2, 40))
        self.assertFalse(valid_interval(0, 121, 200))
        self.assertFalse(valid_interval(0, float("nan"), 20))

    def test_captions_are_clipped_to_selection(self):
        segments = [{"start": 2, "end": 8, "text": "Hello {world}"},
                    {"start": 20, "end": 25, "text": "Outside"}]
        result = make_captions(segments, 5, 10)
        self.assertIn("0:00:00.00,0:00:03.00", result)
        self.assertNotIn("Outside", result)
        self.assertIn("Hello (world)", result)

    def test_suggestions_do_not_overlap(self):
        segments = [{"start": i * 10, "end": (i+1) * 10,
                     "text": "Why is this important? Here is a useful example of how it works."}
                    for i in range(20)]
        clips = suggest_clips(segments)
        self.assertTrue(clips)
        self.assertLessEqual(len(clips), 5)
        ordered = sorted(clips, key=lambda c: c["start"])
        for first, second in zip(ordered, ordered[1:]):
            self.assertLessEqual(first["end"], second["start"])
        for clip in clips:
            self.assertTrue(20 <= clip["end"] - clip["start"] <= 60)

    def test_empty(self):
        self.assertEqual(suggest_clips([]), [])

    def test_does_not_join_distant_scenes(self):
        segments = [
            {"start": 0, "end": 12, "text": "This camera records a clear image in daylight."},
            {"start": 40, "end": 52, "text": "The battery lasts all afternoon on a single charge."},
        ]
        self.assertEqual(suggest_clips(segments), [])

    def test_requires_a_finished_thought(self):
        segments = [{"start": 0, "end": 25,
                     "text": "And then we were talking about the camera and what it can"}]
        self.assertEqual(suggest_clips(segments), [])

    def test_prefers_independent_opening(self):
        segments = [
            {"start": 0, "end": 10, "text": "And then it makes everything better."},
            {"start": 10, "end": 20, "text": "Why does a camera need a larger battery?"},
            {"start": 20, "end": 30, "text": "A larger battery lets the camera record longer."},
        ]
        clips = suggest_clips(segments, min_seconds=15)
        self.assertTrue(clips)
        self.assertEqual(clips[0]["start"], 10)


if __name__ == "__main__":
    unittest.main()
