import unittest

from clipping import ass_time, make_captions, suggest_clips, valid_interval


class ClippingTests(unittest.TestCase):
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


if __name__ == "__main__":
    unittest.main()
