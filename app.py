import re
from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from db import (
    add_cat, del_tx, get_data, get_engine, get_months, get_backup,
    init_db, restore_backup, add_transactions, save_tx, update_tx,
)
from data import backup_csv, clean_backup, clean_csv, csv_mau


st.set_page_config(page_title="Quản lý chi tiêu", layout="wide")
try:
    db = get_engine()
    init_db(db)

except Exception as e:
    st.error(f"Không khởi tạo được ứng dụng: {e}")
    st.stop()


st.title("Quản lý chi tiêu cá nhân")
st.caption("Ghi nhận, phân loại và theo dõi thu chi của bạn")


def fmt(n):
    return f"{n:,.0f} ₫"


def parse_money(s):
    digits = re.sub(r"\D", "", str(s or ""))
    return int(digits) if digits else 0


def money_words(n):
    parts = []
    for unit, name in ((1_000_000_000, "tỷ"), (1_000_000, "triệu"), (1_000, "nghìn")):
        if n >= unit:
            parts.append(f"{n // unit} {name}")
            n %= unit
    if n:
        parts.append(f"{n} đồng")
    return " ".join(parts) if parts else "0 đồng"


def _reformat_money(key):
    v = parse_money(st.session_state.get(key, ""))
    st.session_state[key] = f"{v:,}" if v else ""


def money_input(label, key, default=0, container=st):
    if key not in st.session_state:
        st.session_state[key] = f"{default:,}" if default else ""
    container.text_input(label, key=key, on_change=_reformat_money, args=(key,),
                         placeholder="VD: 1,500,000")
    value = parse_money(st.session_state[key])
    if value:
        container.caption(f"= {fmt(value)} ({money_words(value)})")
    return value


def in_month(data, month, typ=None):
    rows = data[data["date"].astype(str).str[:7] == month]
    return rows[rows["type"] == typ] if typ else rows


df = get_data(db)
months = get_months(db)
today = date.today()
month_now = today.strftime("%Y-%m")
month = st.selectbox("Tháng xem", months or [month_now], index=0)
tab1, tab2, tab3 = st.tabs(["Tổng quan", "Giao dịch", "Dữ liệu"])


with tab1:
    st.subheader(f"Tổng quan tháng {month}")
    dm = in_month(df, month)
    income = dm.loc[dm["type"] == "Thu", "amount"].sum()
    expense = dm.loc[dm["type"] == "Chi", "amount"].sum()
    balance = income - expense
    a, b, c = st.columns(3)
    a.metric("Tổng thu", fmt(income))
    b.metric("Tổng chi", fmt(expense))
    c.metric("Số dư ngân sách", fmt(balance))

    if dm.empty:
        st.info("Chưa có giao dịch trong tháng. Thêm giao dịch hoặc nhập CSV ở tab Giao dịch/Dữ liệu!")
    else:
        left, right = st.columns(2)
        by_cat = (
            dm[dm["type"] == "Chi"]
            .groupby("category", as_index=False)["amount"]
            .sum()
            .sort_values("amount", ascending=False)
        )
        if not by_cat.empty:
            fig_pie = px.pie(
                by_cat, names="category", values="amount", hole=0.45,
                title="Cơ cấu chi tiêu theo danh mục",
                color_discrete_sequence=px.colors.qualitative.Set2,
            )
            fig_pie.update_traces(
                textposition="inside", textinfo="percent",
                hovertemplate="%{label}<br>Số tiền: %{value:,.0f} ₫ (%{percent})<extra></extra>",
            )
            fig_pie.update_layout(margin=dict(t=50, b=20, l=20, r=20), legend_title_text="Danh mục")
            left.plotly_chart(fig_pie, width="stretch")
        else:
            left.info("Chưa có khoản chi trong tháng này.")

        daily = (
            dm.dropna(subset=["date"])
            .groupby(["date", "type"], as_index=False)["amount"]
            .sum()
            .sort_values("date")
        )
        if not daily.empty:
            daily["ngay"] = daily["date"].dt.strftime("%d/%m")
            day_order = daily["ngay"].drop_duplicates().tolist()
            fig_daily = px.bar(
                daily, x="ngay", y="amount", color="type", barmode="group",
                title="Thu chi theo ngày",
                labels={"ngay": "Ngày", "amount": "Số tiền (₫)", "type": "Loại"},
                color_discrete_map={"Thu": "#287C6E", "Chi": "#E05A47"},
                category_orders={"ngay": day_order, "type": ["Thu", "Chi"]},
            )
            fig_daily.update_traces(
                hovertemplate="%{fullData.name}<br>Ngày %{x}: %{y:,.0f} ₫<extra></extra>"
            )
            fig_daily.update_layout(
                xaxis_type="category", yaxis_tickformat=",.0f",
                margin=dict(t=50, b=20, l=20, r=20), legend_title_text="",
            )
            right.plotly_chart(fig_daily, width="stretch")

    valid_df = df.dropna(subset=["date"]).copy()
    if not valid_df.empty:
        valid_df["month"] = valid_df["date"].dt.strftime("%Y-%m")
        months_12 = sorted(valid_df["month"].unique())[-12:]
        trend = (
            valid_df[valid_df["type"] == "Chi"]
            .groupby("month")["amount"]
            .sum()
            .reindex(months_12, fill_value=0)
            .reset_index()
        )
        if trend["amount"].sum() > 0:
            fig_trend = px.bar(
                trend, x="month", y="amount",
                title="Xu hướng chi tiêu 12 tháng gần nhất",
                labels={"month": "Tháng", "amount": "Chi tiêu (₫)"},
                color_discrete_sequence=["#287C6E"],
            )
            fig_trend.update_traces(
                texttemplate="%{y:,.0f} ₫", textposition="outside", cliponaxis=False,
                hovertemplate="Tháng %{x}<br>Chi tiêu: %{y:,.0f} ₫<extra></extra>",
            )
            fig_trend.update_layout(
                xaxis_type="category", yaxis_tickformat=",.0f", bargap=0.4,
                uniformtext_minsize=9, uniformtext_mode="hide",
                margin=dict(t=60, b=20, l=20, r=20),
            )
            st.plotly_chart(fig_trend, width="stretch")
        
        if income > 0 or expense > 0:
            st.subheader("Tiến độ ngân sách")
            ratio = min(expense / income, 1.0) if income else 1.0
            st.write(f"Đã chi: {fmt(expense)} / {fmt(income)}")
            st.progress(ratio)

with tab2:
    st.subheader("Giao dịch")
    with st.expander("Thêm danh mục"):
        with st.form("add_cat", clear_on_submit=True):
            a, b = st.columns(2)
            cn = a.text_input("Tên danh mục")
            ct = b.selectbox("Áp dụng cho", ["Chi", "Thu"])
            if st.form_submit_button("Tạo danh mục"):
                if cn.strip():
                    add_cat(db, cn.strip(), ct)
                    st.success("Đã tạo danh mục.")
                    st.rerun()
                else:
                    st.error("Tên danh mục không được để trống")

    with st.expander("Thêm giao dịch", expanded=df.empty):
        n = st.session_state.get("tx_n", 0)
        a, b, c = st.columns(3)
        typ = a.selectbox("Loại", ["Chi", "Thu"], key=f"typ_add_{n}")
        cats = get_data(db, "category", typ)
        cat = (b.selectbox("Danh mục", cats, key=f"cat_add_{n}") if cats
               else b.text_input("Danh mục mới", key=f"cat_new_{n}"))
        day = c.date_input("Ngày", value=today, key=f"day_add_{n}")
        amt = money_input("Số tiền (₫)", f"amt_add_{n}")
        note = st.text_input("Ghi chú", key=f"note_add_{n}")
        if st.button("Lưu giao dịch"):
            if amt <= 0 or not cat:
                st.error("Nhập số tiền lớn hơn 0 và chọn danh mục.")
            else:
                try:
                    save_tx(db, day, typ, cat, amt, note)
                    st.session_state.tx_n = n + 1
                    st.rerun()
                except ValueError as e:
                    st.error(str(e))

    with st.expander("Lọc và tìm giao dịch"):
        if not df.empty:
            lo, hi = df["date"].min().date(), df["date"].max().date()
        else:
            lo, hi = today, today
        dates = st.date_input("Khoảng ngày", value=(lo, hi))
        q = st.text_input("Tìm trong ghi chú hoặc danh mục")
        kinds = st.multiselect("Loại giao dịch", ["Thu", "Chi"], default=["Thu", "Chi"])
    view = df.copy()
    
    if not view.empty:
        if len(dates) == 2:
            view = view[(view["date"].dt.date >= dates[0]) & (view["date"].dt.date <= dates[1])]
        view = view[view["type"].isin(kinds)]
        if q:
            view = view[view["category"].str.contains(q, case=False, na=False) |
                        view["note"].str.contains(q, case=False, na=False)]
        st.dataframe(view[["id", "date", "type", "category", "amount", "note"]],
                     use_container_width=True, hide_index=True)
        
        ids = view["id"].tolist()
        if ids:
            with st.expander("Sửa hoặc xóa giao dịch"):
                tid = st.selectbox("Chọn mã giao dịch", ids)
                row = view[view["id"] == tid].iloc[0]
                a, b, c = st.columns(3)
                et = a.selectbox("Loại", ["Chi", "Thu"], index=["Chi", "Thu"].index(row["type"]),key=f"et_{tid}")
                ecats = get_data(db, "category", et)
                ec = (b.selectbox("Danh mục", ecats,
                                index=ecats.index(row["category"]) if row["category"] in ecats else 0,
                                key=f"ec_{tid}")
                      if ecats else b.text_input("Danh mục", row["category"], key=f"ec_{tid}"))
                ed = c.date_input("Ngày", value=row["date"].date(), key=f"ed_{tid}")
                ea = money_input("Số tiền (₫)", f"amt_edit_{tid}", default=int(row["amount"]))
                en = st.text_input("Ghi chú", row["note"] or "", key=f"en_{tid}")
                x, y = st.columns(2)
                save = x.button("Cập nhật")
                delete = y.button("Xóa giao dịch")
                if save:
                    if ea <= 0:
                        st.error("Số tiền phải lớn hơn 0!")
                    else:
                        try:
                            update_tx(db, tid, ed, et, ec, ea, en)
                            st.session_state.pop(f"amt_edit_{tid}", None)
                            st.rerun()
                        except ValueError as e:
                            st.error(str(e))
                if delete:
                    del_tx(db, tid)
                    st.session_state.pop(f"amt_edit_{tid}", None)
                    st.rerun()
    else:
        st.info("Chưa có giao dịch")

with tab3:
    st.subheader("Sao lưu và khôi phục CSV")
    st.write("Ngân sách được tính lại từ các giao dịch Thu và Chi trong CSV sao lưu.")
    txs, cats, budgets = get_backup(db)
    st.download_button(
        "Xuất toàn bộ dữ liệu",
        backup_csv(txs, cats, budgets),
        "sao_luu_chi_tieu.csv",
        "text/csv",
        use_container_width=True,
    )
    st.download_button("Tải CSV mẫu giao dịch", csv_mau(), "mau_giao_dich.csv", "text/csv")

    file = st.file_uploader("Chọn CSV để nhập hoặc khôi phục", type="csv")
    if file:
        try:
            raw = pd.read_csv(file)
            cols = [str(c).strip().lower() for c in raw.columns]
            if "record_type" in cols:
                backup, bad = clean_backup(raw)
                bt, bc, bb = backup
                st.write(f"Bản sao lưu: {len(bt)} giao dịch, {len(bc)} danh mục, {len(bb)} mục ngân sách cũ; {bad} dòng lỗi.")
                if bad:
                    st.error("Có dòng sai định dạng hoặc thiếu danh mục. Không khôi phục để tránh mất dữ liệu.")
                else:
                    st.button("Khôi phục bản sao lưu")
                    try:
                        restore_backup(db, backup)
                        st.success("Đã khôi phục đầy đủ dữ liệu.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            else:
                clean, bad = clean_csv(raw)
                st.write(f"CSV giao dịch: {len(clean)} dòng hợp lệ, {bad} dòng lỗi.")
                st.dataframe(clean, use_container_width=True, hide_index=True)
                if st.button("Thêm các giao dịch hợp lệ", disabled=clean.empty):
                    try:
                        add_transactions(db, clean)
                        st.success(f"Đã nhập {len(clean)} giao dịch.")
                        st.rerun()
                    except ValueError as e:
                        st.error(str(e))
        except Exception as e:
            st.error(f"Không đọc được CSV: {e}.")
