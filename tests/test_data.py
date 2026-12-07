import unittest

import pandas as pd

from data import clean_csv


class CsvTests(unittest.TestCase):
    def test_clean_rows_and_count_invalid(self):
        raw = pd.DataFrame([
            {" DATE ": "2026-12-01", "TYPE": "expense", "Category": "Food", "Amount": "1,500", "Note": " lunch "},
            {" DATE ": "bad-date", "TYPE": "Chi", "Category": "Food", "Amount": 200, "Note": ""},
            {" DATE ": "2026-12-02", "TYPE": "other", "Category": "Food", "Amount": "bad", "Note": ""},
        ])

        clean, bad = clean_csv(raw)

        self.assertEqual(len(clean), 1)
        self.assertEqual(bad, 2)
        self.assertEqual(clean.loc[0, "type"], "Chi")
        self.assertEqual(clean.loc[0, "amount"], 1500)
        self.assertEqual(clean.loc[0, "note"], "lunch")
        self.assertNotIn("source", clean.columns)

    def test_missing_required_column(self):
        with self.assertRaises(ValueError):
            clean_csv(pd.DataFrame({"date": [], "amount": []}))


if __name__ == "__main__":
    unittest.main()
