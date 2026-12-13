import unittest
from app.film_planner import plan_shots

class FilmPlannerTests(unittest.TestCase):
    def test_exact_duration(self):
        for duration in (5, 10, 15, 20, 30, 40, 50, 60, 300, 3600, 7200):
            shots = plan_shots(duration)
            self.assertEqual(sum(s.duration_seconds for s in shots), duration)
            self.assertTrue(all(0 < s.duration_seconds <= 12 for s in shots))
            self.assertEqual([s.start_seconds for s in shots], list(range(0, duration, 12)))

    def test_invalid_duration(self):
        for duration in (0, 7201):
            with self.assertRaises(ValueError):
                plan_shots(duration)

if __name__ == "__main__":
    unittest.main()
