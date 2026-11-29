import pandas as pd


def clean_csv(df):
    """Chuẩn hóa CSV date,type,category,amount,note; trả dữ liệu hợp lệ và số dòng lỗi."""
    df = df.copy()
    df.columns = [str(c).strip().lower() for c in df.columns]
    need = {"date", "type", "category", "amount"}
    if not need.issubset(df.columns):
        raise ValueError("Thiếu cột bắt buộc: date,type,category,amount")
    if "note" not in df:
        df["note"] = ""
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date
    df["type"] = df["type"].astype(str).str.strip().str.lower().map(
        {"chi": "Chi", "expense": "Chi", "thu": "Thu", "income": "Thu"})
    df["category"] = df["category"].fillna("").astype(str).str.strip()
    df["amount"] = pd.to_numeric(df["amount"].astype(str).str.replace(",", "", regex=False), errors="coerce")
    df["note"] = df["note"].fillna("").astype(str).str.strip()
    ok = df["date"].notna() & df["type"].notna() & df["category"].ne("") & df["amount"].gt(0)
    out = df.loc[ok, ["date", "type", "category", "amount", "note"]].reset_index(drop=True)
    return out, len(df) - len(out)


def csv_mau():
    df = pd.DataFrame([
        {"date": "2026-01-05", "type": "Chi", "category": "Ăn uống", "amount": 85000, "note": "Bữa trưa"},
        {"date": "2026-01-10", "type": "Thu", "category": "Lương", "amount": 12000000, "note": "Lương tháng"},
    ])
    return df.to_csv(index=False).encode("utf-8-sig")
