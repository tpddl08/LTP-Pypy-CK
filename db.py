import os

import pandas as pd
import streamlit as st
from sqlalchemy import create_engine, text


@st.cache_resource
def get_engine():
    url = os.getenv("DATABASE_URL", "")
    if not url:
        try:
            url = st.secrets["DATABASE_URL"]
        except Exception:
            return None
    if url.startswith("postgres://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgres://")
    elif url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
    return create_engine(url, pool_pre_ping=True)


def uid():
    user_id = st.session_state.get("user_id")
    if user_id is None:
        raise RuntimeError("Cần đăng nhập để truy cập dữ liệu")
    return user_id


def init_db(db):
    if db is None:
        st.session_state.setdefault("accounts", {})
        return
    sqls = [
        "CREATE TABLE IF NOT EXISTS users (id SERIAL PRIMARY KEY, username TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL, created TIMESTAMPTZ DEFAULT NOW())",
        "CREATE TABLE IF NOT EXISTS category (id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, name TEXT NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')))",
        "CREATE TABLE IF NOT EXISTS tx (id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, day DATE NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), category TEXT NOT NULL, amount NUMERIC(14,2) NOT NULL CHECK(amount > 0), note TEXT DEFAULT '', source TEXT DEFAULT 'Nhập tay', created TIMESTAMPTZ DEFAULT NOW())",
        "CREATE TABLE IF NOT EXISTS budget (id SERIAL PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE, month TEXT NOT NULL, category TEXT NOT NULL, amount NUMERIC(14,2) NOT NULL CHECK(amount > 0))",
    ]
    with db.begin() as c:
        for sql in sqls:
            c.execute(text(sql))
        c.execute(text("ALTER TABLE category ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"))
        c.execute(text("ALTER TABLE tx ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"))
        c.execute(text("ALTER TABLE budget ADD COLUMN IF NOT EXISTS user_id INTEGER REFERENCES users(id) ON DELETE CASCADE"))
        c.execute(text("ALTER TABLE category DROP CONSTRAINT IF EXISTS category_name_type_key"))
        c.execute(text("ALTER TABLE budget DROP CONSTRAINT IF EXISTS budget_month_category_key"))
        c.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS category_user_name_type ON category(user_id,name,type)"))
        c.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS budget_user_month_category ON budget(user_id,month,category)"))
        c.execute(text("CREATE INDEX IF NOT EXISTS tx_user_day ON tx(user_id,day)"))


def init_user_data(db, user_id):
    names = [("Ăn uống", "Chi"), ("Di chuyển", "Chi"), ("Nhà ở", "Chi"),
             ("Hóa đơn", "Chi"), ("Mua sắm", "Chi"), ("Y tế", "Chi"),
             ("Giải trí", "Chi"), ("Khác", "Chi"), ("Lương", "Thu"),
             ("Thưởng", "Thu"), ("Đầu tư", "Thu"), ("Thu nhập khác", "Thu")]
    if db is None:
        st.session_state.setdefault(f"cats_{user_id}", names.copy())
        st.session_state.setdefault(f"txs_{user_id}", [])
        st.session_state.setdefault(f"budgets_{user_id}", [])
        return
    with db.begin() as c:
        for name, typ in names:
            c.execute(text("INSERT INTO category(user_id,name,type) VALUES(:u,:n,:t) ON CONFLICT DO NOTHING"),
                      {"u": user_id, "n": name, "t": typ})


def get_data(db, table="tx", typ=None):
    user_id = uid()
    if db is None:
        if table == "category":
            return sorted(n for n, t in st.session_state[f"cats_{user_id}"] if t == typ)
        cols = ["id", "date", "type", "category", "amount", "note", "source"]
        df = pd.DataFrame(st.session_state[f"txs_{user_id}"], columns=cols)
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df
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
    if db is None:
        return sorted({x["date"].strftime("%Y-%m") for x in st.session_state[f"txs_{user_id}"]}, reverse=True)
    with db.connect() as c:
        q = "SELECT DISTINCT TO_CHAR(day,'YYYY-MM') AS m FROM tx WHERE user_id=:u ORDER BY m DESC"
        return pd.read_sql(text(q), c, params={"u": user_id})["m"].tolist()


def save_tx(db, day, typ, cat, amt, note, src):
    user_id = uid()
    if db is None:
        rows = st.session_state[f"txs_{user_id}"]
        tid = max((x["id"] for x in rows), default=0) + 1
        rows.append({"id": tid, "date": day, "type": typ, "category": cat,
                     "amount": amt, "note": note, "source": src})
        return
    with db.begin() as c:
        c.execute(text("INSERT INTO tx(user_id,day,type,category,amount,note,source) VALUES(:u,:d,:t,:c,:a,:n,:s)"),
                  {"u": user_id, "d": day, "t": typ, "c": cat, "a": amt, "n": note, "s": src})


def update_tx(db, tid, day, typ, cat, amt, note):
    user_id = uid()
    if db is None:
        for x in st.session_state[f"txs_{user_id}"]:
            if x["id"] == tid:
                x.update(date=day, type=typ, category=cat, amount=amt, note=note)
                break
        return
    with db.begin() as c:
        c.execute(text("UPDATE tx SET day=:d,type=:t,category=:c,amount=:a,note=:n WHERE id=:i AND user_id=:u"),
                  {"i": tid, "u": user_id, "d": day, "t": typ, "c": cat, "a": amt, "n": note})


def del_tx(db, tid):
    user_id = uid()
    if db is None:
        st.session_state[f"txs_{user_id}"] = [x for x in st.session_state[f"txs_{user_id}"] if x["id"] != tid]
        return
    with db.begin() as c:
        c.execute(text("DELETE FROM tx WHERE id=:i AND user_id=:u"), {"i": tid, "u": user_id})


def add_cat(db, name, typ):
    user_id = uid()
    if db is None:
        pair = (name, typ)
        rows = st.session_state[f"cats_{user_id}"]
        if pair not in rows:
            rows.append(pair)
        return
    with db.begin() as c:
        c.execute(text("INSERT INTO category(user_id,name,type) VALUES(:u,:n,:t) ON CONFLICT DO NOTHING"),
                  {"u": user_id, "n": name, "t": typ})


def save_budget(db, month, cat, amt):
    user_id = uid()
    if db is None:
        rows = st.session_state[f"budgets_{user_id}"]
        for x in rows:
            if x["month"] == month and x["category"] == cat:
                x["amount"] = amt
                return
        rows.append({"month": month, "category": cat, "amount": amt})
        return
    with db.begin() as c:
        q = "INSERT INTO budget(user_id,month,category,amount) VALUES(:u,:m,:c,:a) ON CONFLICT(user_id,month,category) DO UPDATE SET amount=EXCLUDED.amount"
        c.execute(text(q), {"u": user_id, "m": month, "c": cat, "a": amt})


def get_budgets(db, month):
    user_id = uid()
    if db is None:
        rows = [{"category": x["category"], "amount": x["amount"]}
                for x in st.session_state[f"budgets_{user_id}"] if x["month"] == month]
        return pd.DataFrame(rows, columns=["category", "amount"])
    with db.connect() as c:
        q = "SELECT category,amount FROM budget WHERE user_id=:u AND month=:m ORDER BY category"
        return pd.read_sql(text(q), c, params={"u": user_id, "m": month})


def del_budget(db, month, cat):
    user_id = uid()
    if db is None:
        st.session_state[f"budgets_{user_id}"] = [
            x for x in st.session_state[f"budgets_{user_id}"] if (x["month"], x["category"]) != (month, cat)]
        return
    with db.begin() as c:
        c.execute(text("DELETE FROM budget WHERE user_id=:u AND month=:m AND category=:c"),
                  {"u": user_id, "m": month, "c": cat})
