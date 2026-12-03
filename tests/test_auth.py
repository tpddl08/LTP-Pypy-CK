import unittest
from unittest.mock import patch

import streamlit as st

import auth
import db


class AuthTests(unittest.TestCase):
    def setUp(self):
        self.state = {}
        self.session = patch.object(st, "session_state", self.state)
        self.session.start()
        db.init_db(None)

    def tearDown(self):
        self.session.stop()

    def test_password_hash(self):
        password = "safe-pass-123"
        saved = auth._hash(password)

        self.assertNotIn(password, saved)
        self.assertTrue(auth._valid(password, saved))
        self.assertFalse(auth._valid("wrong-pass", saved))

    def test_register_login_and_data_isolation(self):
        alice, error = auth.register(None, "Alice", "alice-pass-123")
        self.assertIsNone(error)
        bob, error = auth.register(None, "Bob", "bob-pass-123")
        self.assertIsNone(error)

        self.assertIsNone(auth.login(None, "alice", "wrong-pass"))
        self.assertEqual(auth.login(None, "ALICE", "alice-pass-123")["id"], alice["id"])

        self.state["user_id"] = alice["id"]
        db.add_cat(None, "Private", "Chi")
        db.save_tx(None, "2026-12-01", "Chi", "Private", 1200, "test", "test")

        self.state["user_id"] = bob["id"]
        self.assertTrue(db.get_data(None).empty)
        self.assertNotIn("Private", db.get_data(None, "category", "Chi"))

        auth.logout()
        self.assertNotIn("user_id", self.state)

    def test_registration_validation(self):
        user, error = auth.register(None, "ab", "short")
        self.assertIsNone(user)
        self.assertIsNotNone(error)


if __name__ == "__main__":
    unittest.main()
