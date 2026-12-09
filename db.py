from pathlib import Path
import os
import sqlite3

import pandas as pd
import streamlit as st


def get_engine():
    db_path = Path(os.environ.get("SQLITE_PATH", Path(__file__).resolve().parent / "database.db")).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if st.session_state.get("db_path") != str(db_path):
        previous = st.session_state.get("db")
        if previous is not None:
            filename = previous.execute("PRAGMA database_list").fetchone()[2]
            if not filename:
                st.session_state.legacy_memory_db = previous
        conn = sqlite3.connect(str(db_path), check_same_thread=False)
        conn.execute("PRAGMA foreign_keys=ON")
        conn.execute("PRAGMA journal_mode=WAL")
        st.session_state.db = conn
        st.session_state.db_path = str(db_path)
    return st.session_state.db


def _has_table(db, name):
    return db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone()


def _cols(db, name):
    return {row[1] for row in db.execute(f"PRAGMA table_info({name})")}


def _migrate_single_user(db):
    db.execute("BEGIN IMMEDIATE")
    try:
        cats = []
        txs = []
        budgets = []
        if _has_table(db, "category"):
            cats = db.execute("SELECT MIN(id),name,type FROM category GROUP BY name,type").fetchall()
        if _has_table(db, "tx"):
            cols = _cols(db, "tx")
            note = "note" if "note" in cols else "''"
            created = "created" if "created" in cols else "CURRENT_TIMESTAMP"
            txs = db.execute(f"SELECT id,day,type,category,amount,{note},{created} FROM tx").fetchall()
        if _has_table(db, "budget"):
            budgets = db.execute("SELECT MIN(id),month,category,SUM(amount) FROM budget GROUP BY month,category").fetchall()

        db.execute("CREATE TABLE category_new (id INTEGER PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), UNIQUE(name,type))")
        db.execute("CREATE TABLE tx_new (id INTEGER PRIMARY KEY, day DATE NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), note TEXT DEFAULT '', created TEXT DEFAULT CURRENT_TIMESTAMP)")
        db.execute("CREATE TABLE budget_new (id INTEGER PRIMARY KEY, month TEXT NOT NULL, category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), UNIQUE(month,category))")
        db.executemany("INSERT INTO category_new(id,name,type) VALUES(?,?,?)", cats)
        db.executemany("INSERT INTO tx_new(id,day,type,category,amount,note,created) VALUES(?,?,?,?,?,?,?)", txs)
        db.executemany("INSERT INTO budget_new(id,month,category,amount) VALUES(?,?,?,?)", budgets)

        for name in ("tx", "budget", "category", "users"):
            if _has_table(db, name):
                db.execute(f"DROP TABLE {name}")
        for name in ("category", "tx", "budget"):
            db.execute(f"ALTER TABLE {name}_new RENAME TO {name}")
        db.execute("CREATE INDEX IF NOT EXISTS tx_day ON tx(day)")
        db.commit()
    except Exception:
        db.rollback()
        raise


def init_db(db):
    tables = ("category", "tx", "budget")
    if _has_table(db, "users") or any(_has_table(db, name) and "user_id" in _cols(db, name) for name in tables):
        _migrate_single_user(db)
    else:
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS category (id INTEGER PRIMARY KEY, name TEXT NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), UNIQUE(name,type))")
            db.execute("CREATE TABLE IF NOT EXISTS tx (id INTEGER PRIMARY KEY, day DATE NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), note TEXT DEFAULT '', created TEXT DEFAULT CURRENT_TIMESTAMP)")
            db.execute("CREATE TABLE IF NOT EXISTS budget (id INTEGER PRIMARY KEY, month TEXT NOT NULL, category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), UNIQUE(month,category))")
            db.execute("CREATE INDEX IF NOT EXISTS tx_day ON tx(day)")
        if "source" in _cols(db, "tx"):
            with db:
                db.execute("CREATE TABLE tx_new (id INTEGER PRIMARY KEY, day DATE NOT NULL, type TEXT NOT NULL CHECK(type IN ('Thu','Chi')), category TEXT NOT NULL, amount NUMERIC NOT NULL CHECK(amount > 0), note TEXT DEFAULT '', created TEXT DEFAULT CURRENT_TIMESTAMP)")
                db.execute("INSERT INTO tx_new(id,day,type,category,amount,note,created) SELECT id,day,type,category,amount,note,created FROM tx")
                db.execute("DROP TABLE tx")
                db.execute("ALTER TABLE tx_new RENAME TO tx")
                db.execute("CREATE INDEX IF NOT EXISTS tx_day ON tx(day)")
    seed_categories(db)
    legacy = st.session_state.pop("legacy_memory_db", None)
    if legacy is not None:
        with db:
            for row in legacy.execute("SELECT name,type FROM category"):
                db.execute("INSERT OR IGNORE INTO category(name,type) VALUES(?,?)", row)
            for row in legacy.execute("SELECT day,type,category,amount,note,created FROM tx"):
                db.execute("INSERT INTO tx(day,type,category,amount,note,created) VALUES(?,?,?,?,?,?)", row)
            for row in legacy.execute("SELECT month,category,amount FROM budget"):
                db.execute("INSERT INTO budget(month,category,amount) VALUES(?,?,?) ON CONFLICT(month,category) DO UPDATE SET amount=excluded.amount", row)
        legacy.close()


def seed_categories(db):
    names = [("Ăn uống", "Chi"), ("Di chuyển", "Chi"), ("Nhà ở", "Chi"),
             ("Hóa đơn", "Chi"), ("Mua sắm", "Chi"), ("Y tế", "Chi"),
             ("Giải trí", "Chi"), ("Khác", "Chi"), ("Lương", "Thu"),
             ("Thưởng", "Thu"), ("Đầu tư", "Thu"), ("Thu nhập khác", "Thu")]
    with db:
        db.executemany("INSERT INTO category(name,type) VALUES(?,?) ON CONFLICT DO NOTHING", names)


def get_data(db, table="tx", typ=None):
    if table == "category":
        return pd.read_sql("SELECT name FROM category WHERE type=? ORDER BY name", db, params=(typ,))["name"].tolist()
    q = "SELECT id,day AS date,type,category,amount,note FROM tx ORDER BY day DESC,id DESC"
    df = pd.read_sql(q, db)
    if not df.empty:
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        df["amount"] = pd.to_numeric(df["amount"])
    return df


def get_months(db):
    q = "SELECT DISTINCT strftime('%Y-%m',day) AS m FROM tx ORDER BY m DESC"
    return pd.read_sql(q, db)["m"].dropna().tolist()


def get_backup(db):
    txs = pd.read_sql("SELECT id,day AS date,type,category,amount,note,created FROM tx ORDER BY id", db)
    cats = pd.read_sql("SELECT id,name AS category,type FROM category ORDER BY id", db)
    budgets = pd.read_sql("SELECT id,month,category,amount FROM budget ORDER BY id", db)
    return txs, cats, budgets


def _date(value):
    return value.isoformat() if hasattr(value, "isoformat") else value


def _check_expense(db, day, amt, exclude=None, income=0):
    month = str(_date(day))[:7]
    def total(typ):
        q = "SELECT COALESCE(SUM(amount),0) FROM tx WHERE type=? AND strftime('%Y-%m',day)=?"
        args = [typ, month]
        if exclude is not None:
            q += " AND id<>?"
            args.append(exclude)
        return db.execute(q, args).fetchone()[0]

    spent, received = total("Chi"), total("Thu")
    remaining = float(received) + float(income) - float(spent)
    if float(amt) > remaining:
        raise ValueError(
            f"Khoản chi vượt tổng thu trong tháng {month}. "
            f"Số tiền còn lại: {max(remaining, 0):,.0f} ₫."
        )


def _check_backup(txs):
    flow = {}
    for r in txs.to_dict("records"):
        key = str(_date(r["date"]))[:7]
        totals = flow.setdefault(key, {"Chi": 0, "Thu": 0})
        totals[r["type"]] += float(r["amount"])
    for month, totals in flow.items():
        if totals["Chi"] > totals["Thu"]:
            raise ValueError(f"Dữ liệu có tổng chi vượt tổng thu trong tháng {month}.")


def restore_backup(db, backup):
    txs, cats, budgets = backup
    _check_backup(txs)
    with db:
        db.execute("DELETE FROM tx")
        db.execute("DELETE FROM budget")
        db.execute("DELETE FROM category")
        for row in cats.to_dict("records"):
            vals = (row["category"], row["type"])
            if pd.isna(row["id"]):
                db.execute("INSERT INTO category(name,type) VALUES(?,?)", vals)
            else:
                db.execute("INSERT INTO category(id,name,type) VALUES(?,?,?)", (int(row["id"]), *vals))
        for row in txs.to_dict("records"):
            vals = (_date(row["date"]), row["type"], row["category"], row["amount"], row["note"], row["created"])
            if pd.isna(row["id"]):
                db.execute("INSERT INTO tx(day,type,category,amount,note,created) VALUES(?,?,?,?,?,?)", vals)
            else:
                db.execute("INSERT INTO tx(id,day,type,category,amount,note,created) VALUES(?,?,?,?,?,?,?)",
                           (int(row["id"]), *vals))
        for row in budgets.to_dict("records"):
            vals = (row["month"], row["category"], row["amount"])
            if pd.isna(row["id"]):
                db.execute("INSERT INTO budget(month,category,amount) VALUES(?,?,?)", vals)
            else:
                db.execute("INSERT INTO budget(id,month,category,amount) VALUES(?,?,?,?)", (int(row["id"]), *vals))


def add_transactions(db, rows):
    with db:
        added = {}
        received = {}
        days = {}
        for _, row in rows.iterrows():
            day = _date(row["date"])
            key = str(day)[:7]
            days[key] = day
            if row["type"] == "Chi":
                added[key] = added.get(key, 0) + float(row["amount"])
            elif row["type"] == "Thu":
                received[key] = received.get(key, 0) + float(row["amount"])
        for month, total in added.items():
            _check_expense(db, days[month], total, income=received.get(month, 0))
        for _, row in rows.iterrows():
            db.execute("INSERT INTO category(name,type) VALUES(?,?) ON CONFLICT DO NOTHING", (row["category"], row["type"]))
            db.execute("INSERT INTO tx(day,type,category,amount,note) VALUES(?,?,?,?,?)",
                       (_date(row["date"]), row["type"], row["category"], row["amount"], row["note"]))


def save_tx(db, day, typ, cat, amt, note):
    with db:
        if typ == "Chi":
            _check_expense(db, day, amt)
        db.execute("INSERT INTO category(name,type) VALUES(?,?) ON CONFLICT DO NOTHING", (cat, typ))
        db.execute("INSERT INTO tx(day,type,category,amount,note) VALUES(?,?,?,?,?)",
                   (_date(day), typ, cat, amt, note))


def update_tx(db, tid, day, typ, cat, amt, note):
    with db:
        if typ == "Chi":
            _check_expense(db, day, amt, exclude=tid)
        db.execute("INSERT INTO category(name,type) VALUES(?,?) ON CONFLICT DO NOTHING", (cat, typ))
        db.execute("UPDATE tx SET day=?,type=?,category=?,amount=?,note=? WHERE id=?",
                   (_date(day), typ, cat, amt, note, tid))


def del_tx(db, tid):
    with db:
        db.execute("DELETE FROM tx WHERE id=?", (tid,))


def add_cat(db, name, typ):
    with db:
        db.execute("INSERT INTO category(name,type) VALUES(?,?) ON CONFLICT DO NOTHING", (name, typ))


