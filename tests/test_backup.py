import sqlite3
import unittest
from io import BytesIO

import pandas as pd

import db
from data import backup_csv, clean_backup


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        db.init_db(self.conn)
        db.add_cat(self.conn, "Coffee", "Chi")
        db.save_tx(self.conn, "2026-12-01", "Thu", "Salary", 300000, "Pay", "pay.csv")
        db.save_tx(self.conn, "2026-12-01", "Chi", "Coffee", 45000, "Latte", "bank.csv")

    def tearDown(self):
        self.conn.close()

    def test_backup_restores_transactions_and_categories(self):
        csv = backup_csv(*db.get_backup(self.conn))
        raw = pd.read_csv(BytesIO(csv))
        backup, bad = clean_backup(raw)

        self.assertEqual(bad, 0)
        self.assertEqual(len(backup[0]), 2)
        self.assertIn("Thu", backup[0]["type"].tolist())
        self.assertIn("Chi", backup[0]["type"].tolist())
        self.assertIn("Coffee", backup[1]["category"].tolist())
        self.assertEqual(len(backup[2]), 0)

        db.save_tx(self.conn, "2026-12-02", "Chi", "Other", 1000, "extra", "manual")
        db.restore_backup(self.conn, backup)

        self.assertEqual(len(db.get_data(self.conn)), 2)
        self.assertIn("Coffee", db.get_data(self.conn, "category", "Chi"))
        self.assertNotIn("Other", db.get_data(self.conn, "category", "Chi"))
        saved = self.conn.execute("SELECT source,note FROM tx WHERE category='Coffee'").fetchone()
        self.assertEqual(saved, ("bank.csv", "Latte"))


if __name__ == "__main__":
    unittest.main()
