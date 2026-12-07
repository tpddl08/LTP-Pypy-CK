import sqlite3
import unittest

import db


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        db.init_db(self.conn)

    def tearDown(self):
        self.conn.close()

    def test_income_increases_available_balance(self):
        db.save_tx(self.conn, "2026-12-01", "Thu", "Salary", 150000, "", "")
        db.save_tx(self.conn, "2026-12-02", "Chi", "Food", 150000, "", "")

        with self.assertRaises(ValueError):
            db.save_tx(self.conn, "2026-12-03", "Chi", "Food", 1, "", "")


if __name__ == "__main__":
    unittest.main()
