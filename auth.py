import hashlib
import hmac
import re
import secrets

import streamlit as st
from sqlalchemy import text

from db import init_user_data


_ITER = 600_000


def _hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    raw = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, _ITER)
    return f"pbkdf2_sha256${_ITER}${salt.hex()}${raw.hex()}"


def _valid(password, saved):
    try:
        kind, count, salt, old = saved.split("$")
        count = int(count)
        if kind != "pbkdf2_sha256" or count != _ITER:
            return False
        new = hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), count).hex()
        return hmac.compare_digest(new, old)
    except (ValueError, TypeError):
        return False


def register(db, username, password):
    name = username.strip().lower()
    if not re.fullmatch(r"[a-z0-9_.-]{3,30}", name):
        return None, "Tên đăng nhập cần 3–30 ký tự: chữ, số, dấu chấm, gạch ngang hoặc gạch dưới."
    if len(password) < 8:
        return None, "Mật khẩu cần ít nhất 8 ký tự."
    saved = _hash(password)
    if db is None:
        users = st.session_state.setdefault("accounts", {})
        if name in users:
            return None, "Tên đăng nhập đã được sử dụng."
        user_id = max((x["id"] for x in users.values()), default=0) + 1
        users[name] = {"id": user_id, "password_hash": saved}
    else:
        with db.begin() as c:
            res = c.execute(text("INSERT INTO users(username,password_hash) VALUES(:n,:p) ON CONFLICT(username) DO NOTHING RETURNING id"),
                            {"n": name, "p": saved})
            user_id = res.scalar_one_or_none()
        if user_id is None:
            return None, "Tên đăng nhập đã được sử dụng."
    init_user_data(db, user_id)
    return {"id": user_id, "username": name}, None


def login(db, username, password):
    name = username.strip().lower()
    if db is None:
        user = st.session_state.get("accounts", {}).get(name)
    else:
        with db.connect() as c:
            user = c.execute(text("SELECT id,password_hash FROM users WHERE username=:n"),
                              {"n": name}).mappings().first()
    if not user or not _valid(password, user["password_hash"]):
        return None
    result = {"id": user["id"], "username": name}
    init_user_data(db, result["id"])
    return result


def logout():
    st.session_state.pop("user_id", None)
    st.session_state.pop("username", None)
