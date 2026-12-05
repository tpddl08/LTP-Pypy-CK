from pathlib import Path
import os

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL


@st.cache_resource
def get_engine():
    default = Path(__file__).resolve().with_name("database.db")
    path = Path(os.getenv("SQLITE_PATH", str(default))).expanduser().resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    db = create_engine(URL.create("sqlite", database=str(path)), connect_args={"check_same_thread": False})

    def setup(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA busy_timeout=5000")
        conn.execute("PRAGMA journal_mode=WAL")

    event.listen(db, "connect", setup)
    return db


def uid():
    user_id = st.session_state.get("user_id")
    if user_id is None:
        raise RuntimeError("Cần đăng nhập để truy cập dữ liệu")
    return user_id


def _has_table(c, name):
    return c.execute(text("SELECT 1 FROM sqlite_master WHERE type='table' AND name=:n"), {"n": name}).first()


def _cols(c, name):
    return {row[1] for row in c.exec_driver_sql(f"PRAGMA table_info({name})")}


def _category(c):
    c.execute(text("CREATE TABLE category (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, name TEXT NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')))"))


def _budget(c):
    c.execute(text("CREATE TABLE budget (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, month TEXT NOT NULL, category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0))"))


def init_db(db):
    with db.begin() as c:
        c.execute(text("CREATE TABLE IF NOT EXISTS users (id INTEGER PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created TEXT DEFAULT CURRENT_TIMESTAMP)"))

        if not _has_table(c, "category"):
            _category(c)
        elif "user_id" not in _cols(c, "category"):
            c.execute(text("ALTER TABLE category RENAME TO category_old"))
            _category(c)
            c.execute(text("INSERT INTO category(user_id,name,type) SELECT NULL,name,type FROM category_old"))
            c.execute(text("DROP TABLE category_old"))

        if not _has_table(c, "tx"):
            c.execute(text("CREATE TABLE tx (id INTEGER PRIMARY KEY, user_id INTEGER REFERENCES users(id) ON DELETE CASCADE, day DATE NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), note TEXT DEFAULT '', source TEXT DEFAULT 'Nhập tay', created TEXT DEFAULT CURRENT_TIMESTAMP)"))
        elif "user_id" not in _cols(c, "tx"):
            c.execute(text("ALTER TABLE tx ADD COLUMN user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"))

        if not _has_table(c, "budget"):
            _budget(c)
        elif "user_id" not in _cols(c, "budget"):
            c.execute(text("ALTER TABLE budget RENAME TO budget_old"))
            _budget(c)
            c.execute(text("INSERT INTO budget(user_id,month,category,amount) SELECT NULL,month,category,amount FROM budget_old"))
            c.execute(text("DROP TABLE budget_old"))

        c.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS category_user_name_type ON category(user_id,name,type)"))
        c.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS budget_user_month_category ON budget(user_id,month,category)"))
        c.execute(text("CREATE INDEX IF NOT EXISTS tx_user_day ON tx(user_id,day)"))


def init_user_data(db, user_id):
    names = [("Ăn uống", "Chi"), ("Di chuyển", "Chi"), ("Nhà ở", "Chi"),
             ("Hóa đơn", "Chi"), ("Mua sắm", "Chi"), ("Y tế", "Chi"),
             ("Giải trí", "Chi"), ("Khác", "Chi"), ("Lương", "Thu"),
             ("Thưởng", "Thu"), ("Đầu tư", "Thu"), ("Thu nhập khác", "Thu")]
    with db.begin() as c:
        for name, typ in names:
            c.execute(text("INSERT INTO category(user_id,name,type) VALUES(:u,:n,:t) ON CONFLICT DO NOTHING"),
                      {"u": user_id, "n": name, "t": typ})


def get_data(db, table="tx", typ=None):
    user_id = uid()
    with db.connect() as c:
        if table == "category":
            q = "SELECT name FROM category WHERE user_id=:u AND type=:t ORDER BY name"
            return pd.read_sql(text(q), c, params={"u": user_id, "t": typ})["name"].tolist()
        q = "SELECT id,day AS date,type,category,amount,note,source FROM tx WHERE user_id=:u ORDER BY day DESC,id DESC"
        df = pd.read_sql(text(q), c, params={"u": user_id})
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"], errors="coerce")
            df["amount"] = pd.to_numeric(df["amount"])
        return df


def get_months(db):
    user_id = uid()
    with db.connect() as c:
        q = "SELECT DISTINCT strftime('%Y-%m',day) AS m FROM tx WHERE user_id=:u ORDER BY m DESC"
        return pd.read_sql(text(q), c, params={"u": user_id})["m"].dropna().tolist()


def save_tx(db, day, typ, cat, amt, note, src):
    with db.begin() as c:
        q = "INSERT INTO tx(user_id,day,type,category,amount,note,source) VALUES(:u,:d,:t,:c,:a,:n,:s)"
        c.execute(text(q), {"u": uid(), "d": day, "t": typ, "c": cat, "a": amt, "n": note, "s": src})


def update_tx(db, tid, day, typ, cat, amt, note):
    with db.begin() as c:
        q = "UPDATE tx SET day=:d,type=:t,category=:c,amount=:a,note=:n WHERE id=:i AND user_id=:u"
        c.execute(text(q), {"i": tid, "u": uid(), "d": day, "t": typ, "c": cat, "a": amt, "n": note})


def del_tx(db, tid):
    with db.begin() as c:
        c.execute(text("DELETE FROM tx WHERE id=:i AND user_id=:u"), {"i": tid, "u": uid()})


def add_cat(db, name, typ):
    with db.begin() as c:
        q = "INSERT INTO category(user_id,name,type) VALUES(:u,:n,:t) ON CONFLICT DO NOTHING"
        c.execute(text(q), {"u": uid(), "n": name, "t": typ})


def save_budget(db, month, cat, amt):
    with db.begin() as c:
        q = "INSERT INTO budget(user_id,month,category,amount) VALUES(:u,:m,:c,:a) ON CONFLICT(user_id,month,category) DO UPDATE SET amount=excluded.amount"
        c.execute(text(q), {"u": uid(), "m": month, "c": cat, "a": amt})


def get_budgets(db, month):
    with db.connect() as c:
        q = "SELECT category,amount FROM budget WHERE user_id=:u AND month=:m ORDER BY category"
        return pd.read_sql(text(q), c, params={"u": uid(), "m": month})


def del_budget(db, month, cat):
    with db.begin() as c:
        q = "DELETE FROM budget WHERE user_id=:u AND month=:m AND category=:c"
        c.execute(text(q), {"u": uid(), "m": month, "c": cat})
