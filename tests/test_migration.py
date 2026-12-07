import sqlite3
import unittest

import db


class MigrationTests(unittest.TestCase):
    def test_removes_source_column_from_existing_database(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE TABLE tx(id INTEGER PRIMARY KEY,day DATE,type TEXT,category TEXT,amount NUMERIC,note TEXT,source TEXT,created TEXT)")
        conn.execute("INSERT INTO tx VALUES(1,'2026-12-01','Thu','Salary',1000,'Pay','old.csv','2026-12-01 10:00:00')")
        conn.commit()

        db.init_db(conn)

        cols = {r[1] for r in conn.execute("PRAGMA table_info(tx)")}
        self.assertNotIn("source", cols)
        self.assertEqual(conn.execute("SELECT id,note,created FROM tx").fetchone(),
                         (1, "Pay", "2026-12-01 10:00:00"))
        conn.close()

    def test_removes_accounts_but_keeps_existing_data(self):
        conn = sqlite3.connect(":memory:")
        conn.execute("PRAGMA foreign_keys=ON")
        conn.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY,username TEXT,password_hash TEXT);
            CREATE TABLE category(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),name TEXT,type TEXT,UNIQUE(user_id,name,type));
            CREATE TABLE tx(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),day DATE,type TEXT,category TEXT,amount NUMERIC,note TEXT,source TEXT,created TEXT);
            CREATE TABLE budget(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id),month TEXT,category TEXT,amount NUMERIC);
            INSERT INTO users VALUES(1,'one','hash');
            INSERT INTO users VALUES(2,'two','hash');
            INSERT INTO category VALUES(1,1,'Food','Chi');
            INSERT INTO category VALUES(2,2,'Food','Chi');
            INSERT INTO tx VALUES(10,1,'2026-12-01','Chi','Food',100,'a','one.csv','2026-12-01 10:00:00');
            INSERT INTO tx VALUES(11,2,'2026-12-02','Chi','Food',200,'b','two.csv','2026-12-02 10:00:00');
            INSERT INTO budget VALUES(20,1,'2026-12','Food',300);
            INSERT INTO budget VALUES(21,2,'2026-12','Food',400);
        """)
        conn.commit()

        db.init_db(conn)

        self.assertIsNone(conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='users'").fetchone())
        for table in ("category", "tx", "budget"):
            self.assertNotIn("user_id", {r[1] for r in conn.execute(f"PRAGMA table_info({table})")})
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM tx").fetchone()[0], 2)
        self.assertNotIn("source", {r[1] for r in conn.execute("PRAGMA table_info(tx)")})
        self.assertEqual(conn.execute("SELECT COUNT(*) FROM category WHERE name='Food'").fetchone()[0], 1)
        self.assertEqual(conn.execute("SELECT amount FROM budget WHERE month='2026-12' AND category='Food'").fetchone()[0], 700)
        conn.close()


if __name__ == "__main__":
    unittest.main()
