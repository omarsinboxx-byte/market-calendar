"""Tests for the bounded December 2026 agency schedule corrections."""
import unittest

from fetch_data import apply_official_release_times


def econ(title, day, country="USD", clock="03:30", src="Nasdaq"):
    return {"type": "econ", "date": day, "ts": f"{day}T{clock}:00-05:00",
            "title": title, "country": country, "src": src, "previous": "1%"}


class OfficialScheduleTests(unittest.TestCase):
    def test_feed_rows_move_to_the_four_series_times_in_three_releases(self):
        specs = (("PPI", "2026-12-16", "2026-12-15", "BLS"),
                 ("Core PPI", "2026-12-16", "2026-12-15", "BLS"),
                 ("Retail Sales", "2026-12-17", "2026-12-16", "Census Bureau"),
                 ("Import Price Index", "2026-12-18", "2026-12-17", "BLS"),
                 ("Export Price Index", "2026-12-18", "2026-12-17", "BLS"))
        rows = [econ(title, wrong) for title, wrong, _, _ in specs]
        fixed = apply_official_release_times(rows, "2026-12-13")
        self.assertEqual(len(fixed), len(rows))
        for title, wrong, correct, agency in specs:
            row = next(e for e in fixed if e["title"] == title)
            self.assertEqual(row["date"], correct)
            self.assertEqual(row["ts"], correct + "T08:30:00-05:00")
            self.assertEqual(row["schedule_source"], agency)
            self.assertTrue(row["schedule_url"].startswith("https://www."))
            self.assertEqual((row["src"], row["previous"]), ("Nasdaq", "1%"))
            self.assertEqual(next(e["date"] for e in rows if e["title"] == title), wrong)
        self.assertEqual(apply_official_release_times(fixed, "2026-12-13"), fixed)

    def test_deduplication_and_other_events_unchanged(self):
        correct = econ("PPI m/m", "2026-12-15", clock="08:30", src="Forex Factory")
        duplicate = econ("PPI m/m", "2026-12-16")
        unrelated = [econ("PPI", "2026-12-16", country="JPY"),
                     econ("PPI m/m", "2027-01-14"),
                     econ("Initial Jobless Claims", "2026-12-17"),
                     {"type": "earnings", "date": "2026-12-16", "symbol": "PPI"},
                     {"type": "split", "date": "2026-12-16", "symbol": "ABCD"}]
        fixed = apply_official_release_times([duplicate, correct] + unrelated, "2026-12-13")
        self.assertEqual(fixed[:len(unrelated)], unrelated)
        duplicates = [e for e in fixed if e.get("title") == "PPI m/m"
                      and e["date"].startswith("2026")]
        self.assertEqual(len(duplicates), 1)
        self.assertEqual(duplicates[0]["src"], "Forex Factory")

    def test_missing_feed_gets_official_headlines_and_past_dates_disappear(self):
        fixed = apply_official_release_times([], "2026-12-15")
        self.assertEqual(len(fixed), 4)
        self.assertTrue(all(e["src"] == e["schedule_source"] for e in fixed))
        late = econ("PPI", "2026-12-16")
        fixed = apply_official_release_times([late], "2026-12-16")
        self.assertEqual(len(fixed), 3)
        self.assertNotIn("PPI", {e["title"] for e in fixed})
        self.assertEqual(apply_official_release_times([], "2026-12-19"), [])


if __name__ == "__main__":
    unittest.main()
