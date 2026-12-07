from pathlib import Path

import pandas as pd


BACKUP_COLS = ["record_type", "id", "date", "type", "category", "amount",
               "note", "source", "created", "month"]


def clean_csv(df):
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    need = {"date", "type", "category", "amount"}
    if not need.issubset(df.columns):
        raise ValueError("Thiếu cột bắt buộc: date,type,category,amount")
    for col in ("note", "source"):
        if col not in df:
            df[col] = ""

    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["type"] = df["type"].astype(str).str.strip().str.lower().map(
        {"chi": "Chi", "expense": "Chi", "thu": "Thu", "income": "Thu"})
    df["category"] = df["category"].fillna("").astype(str).str.strip()
    df["amount"] = pd.to_numeric(df["amount"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    df["note"] = df["note"].fillna("").astype(str).str.strip()
    df["source"] = df["source"].fillna("").astype(str).str.strip()
    ok = df["date"].notna() & df["type"].notna() & df["category"].ne("") & df["amount"].gt(0)
    out = df.loc[ok, ["date", "type", "category", "amount", "note", "source"]].reset_index(drop=True)
    return out, len(df) - len(out)


def backup_csv(txs, cats, budgets):
    rows = []
    for r in txs.to_dict("records"):
        rows.append({"record_type": "transaction", **r})
    for r in cats.to_dict("records"):
        rows.append({"record_type": "category", **r})
    for r in budgets.to_dict("records"):
        if r.get("category") == "__all__":
            r["category"] = "So du chung"
        rows.append({"record_type": "budget", **r})
    return pd.DataFrame(rows, columns=BACKUP_COLS).to_csv(index=False).encode("utf-8-sig")


def clean_backup(df):
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    if "record_type" not in df:
        raise ValueError("Không tìm thấy cột record_type của bản sao lưu đầy đủ")

    txs, cats, budgets = [], [], []
    bad = 0
    tx_ids, cat_ids, budget_ids = set(), set(), set()
    cat_keys, budget_keys = set(), set()

    def get_id(row, used):
        value = row.get("id")
        if pd.isna(value) or str(value).strip() == "":
            return None
        n = float(value)
        if n < 1 or not n.is_integer() or int(n) in used:
            raise ValueError
        used.add(int(n))
        return int(n)

    for _, row in df.iterrows():
        kind = str(row.get("record_type", "")).strip().lower()
        try:
            value = row.get("category", "")
            cat = "" if pd.isna(value) else str(value).strip()
            if kind == "transaction":
                day = pd.to_datetime(row.get("date"), errors="coerce")
                typ = str(row.get("type", "")).strip().lower()
                typ = {"chi": "Chi", "expense": "Chi", "thu": "Thu", "income": "Thu"}.get(typ)
                amount = pd.to_numeric(row.get("amount"), errors="coerce")

                if pd.isna(day) or not typ or not cat or pd.isna(amount) or amount <= 0:
                    raise ValueError
                created = row.get("created")
                if pd.isna(created) or str(created).strip() == "":
                    created = None
                else:
                    created = str(created)
                txs.append({"id": get_id(row, tx_ids), "date": day.date(), "type": typ,
                            "category": cat, "amount": float(amount),
                            "note": "" if pd.isna(row.get("note")) else str(row.get("note")),
                            "source": "" if pd.isna(row.get("source")) else str(row.get("source")),
                            "created": created})

            elif kind == "category":
                value = row.get("type", "")
                typ = "" if pd.isna(value) else str(value).strip()
                if typ not in ("Thu", "Chi") or not cat:
                    raise ValueError
                key = (cat, typ)
                if key in cat_keys:
                    raise ValueError
                cat_keys.add(key)
                cats.append({"id": get_id(row, cat_ids), "category": cat, "type": typ})

            elif kind == "budget":
                value = row.get("month", "")
                month = "" if pd.isna(value) else str(value).strip()
                pd.to_datetime(month + "-01", format="%Y-%m-%d", errors="raise")
                amount = pd.to_numeric(row.get("amount"), errors="coerce")
                if cat.casefold() in ("tong", "so du chung", "__all__"):
                    cat = "__all__"
                if not cat or pd.isna(amount) or amount <= 0:
                    raise ValueError
                key = (month, cat)
                if key in budget_keys:
                    raise ValueError
                budget_keys.add(key)
                budgets.append({"id": get_id(row, budget_ids), "month": month,
                                "category": cat, "amount": float(amount)})
            else:
                raise ValueError

        except (TypeError, ValueError, OverflowError):
            bad += 1

    cat_set = {(x["category"], x["type"]) for x in cats}
    for row in txs[:]:
        if (row["category"], row["type"]) not in cat_set:
            txs.remove(row)
            bad += 1
    for row in budgets[:]:
        if row["category"] != "__all__" and (row["category"], "Chi") not in cat_set:
            budgets.remove(row)
            bad += 1

    return (
        (
            pd.DataFrame(txs, columns=["id", "date", "type", "category", "amount", "note", "source", "created"]),
            pd.DataFrame(cats, columns=["id", "category", "type"]),
            pd.DataFrame(budgets, columns=["id", "month", "category", "amount"]),
        ),
        bad,
    )


def csv_mau():
    path = Path(__file__).resolve().parent / "resources" / "mau_giao_dich.csv"
    return path.read_bytes()
