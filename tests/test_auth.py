import unittest
from unittest.mock import patch

import streamlit as st
from sqlalchemy import create_engine, event
from sqlalchemy.pool import StaticPool

import auth
import db


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.session = patch.object(st, "session_state", self.state)
        self.session.start()
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        event.listen(self.engine, "connect", lambda conn, rec: conn.execute("PRAGMA foreign_keys=ON"))
        db.init_db(self.engine)

    def tearDown(self):
        self.engine.dispose()
        self.session.stop()

    def test_password_hash(self):
        password = "safe-pass-123"
        saved = auth._hash(password)

        self.assertNotIn(password, saved)
        self.assertTrue(auth._valid(password, saved))
        self.assertFalse(auth._valid("wrong-pass", saved))

    def test_register_login_and_data_isolation(self):
        alice, error = auth.register(self.engine, "Alice", "alice-pass-123")
        self.assertIsNone(error)
        bob, error = auth.register(self.engine, "Bob", "bob-pass-123")
        self.assertIsNone(error)

        self.assertIsNone(auth.login(self.engine, "alice", "wrong-pass"))
        self.assertEqual(auth.login(self.engine, "ALICE", "alice-pass-123")["id"], alice["id"])

        self.state["user_id"] = alice["id"]
        db.add_cat(self.engine, "Private", "Chi")
        db.save_tx(self.engine, "2026-12-01", "Chi", "Private", 1200, "test", "test")

        self.state["user_id"] = bob["id"]
        self.assertTrue(db.get_data(self.engine).empty)
        self.assertNotIn("Private", db.get_data(self.engine, "category", "Chi"))

        auth.logout()
        self.assertNotIn("user_id", self.state)

    def test_registration_validation(self):
        user, error = auth.register(self.engine, "ab", "short")
        self.assertIsNone(user)
        self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main()
