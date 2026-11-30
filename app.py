from datetime import date

import pandas as pd
import plotly.express as px
import streamlit as st

from auth import login as dang_nhap, logout, register
from db import (
    add_cat, del_budget, del_tx, get_data, get_engine, get_months,
    get_budgets, init_db, save_budget, save_tx, update_tx,
)
from data import clean_csv, csv_mau


st.set_page_config(page_title="Quản lý chi tiêu", layout="wide")

try:
    db = get_engine()
    init_db(db)
except Exception as e:
    st.error(f"Không khởi tạo được ứng dụng: {e}")
    st.stop()

if "user_id" not in st.session_state:
    st.title("Quản lý chi tiêu cá nhân")
    st.caption("Đăng nhập hoặc tạo tài khoản để tiếp tục.")
    login_tab, reg_tab = st.tabs(["Đăng nhập", "Đăng ký"])
    with login_tab:
        with st.form("login_form"):
            name = st.text_input("Tên đăng nhập")
            password = st.text_input("Mật khẩu", type="password")
            sent = st.form_submit_button("Đăng nhập")
        if sent:
            user = dang_nhap(db, name, password)
            if user:
                st.session_state.user_id = user["id"]
                st.session_state.username = user["username"]
                st.rerun()
            st.error("Tên đăng nhập hoặc mật khẩu không đúng.")
    with reg_tab:
        with st.form("register_form"):
            new_name = st.text_input("Tên đăng nhập mới")
            new_password = st.text_input("Mật khẩu mới", type="password")
            confirm = st.text_input("Nhập lại mật khẩu", type="password")
            made = st.form_submit_button("Tạo tài khoản")
        if made:
            if new_password != confirm:
                st.error("Hai mật khẩu chưa khớp.")
            else:
                user, error = register(db, new_name, new_password)
                if error:
                    st.error(error)
                else:
                    st.session_state.user_id = user["id"]
                    st.session_state.username = user["username"]
                    st.rerun()
    if db is None:
        st.info("Chế độ thử không dùng database: tài khoản và dữ liệu chỉ tồn tại trong phiên này.")
    st.stop()

with st.sidebar:
    st.write(f"Tài khoản: **{st.session_state.username}**")
    if st.button("Đăng xuất"):
        logout()
        st.rerun()

st.title("Quản lý chi tiêu cá nhân")
st.caption("Ghi nhận, phân loại và theo dõi thu chi của bạn.")
if db is None:
    st.info("Chế độ thử không dùng database: tài khoản và dữ liệu chỉ tồn tại trong phiên này.")


def fmt(n):
    return f"{n:,.0f} ₫"
import re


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

def load():
    return get_data(db)


df = load()
months = get_months(db)
today = date.today()
month_now = today.strftime("%Y-%m")
month = st.sidebar.selectbox("Tháng xem", months or [month_now], index=0)
tab1, tab2, tab3, tab4 = st.tabs(["Tổng quan", "Giao dịch", "Ngân sách", "Dữ liệu"])

with tab1:
    st.subheader(f"Tổng quan tháng {month}")
    dm = df[df["date"].astype(str).str[:7] == month] if not df.empty else df
    income = dm.loc[dm["type"] == "Thu", "amount"].sum() if not dm.empty else 0
    expense = dm.loc[dm["type"] == "Chi", "amount"].sum() if not dm.empty else 0
    a, b, c = st.columns(3)
    a.metric("Tổng thu", fmt(income))
    b.metric("Tổng chi", fmt(expense))
    c.metric("Còn lại", fmt(income - expense), delta=fmt(income - expense))

    if dm.empty:
        st.info("Chưa có giao dịch trong tháng. Hãy thêm giao dịch hoặc nhập CSV ở tab Giao dịch/Dữ liệu.")
    else:
        left, right = st.columns(2)
        by_cat = dm[dm["type"] == "Chi"].groupby("category", as_index=False)["amount"].sum()
        if not by_cat.empty:
            left.plotly_chart(px.pie(by_cat, names="category", values="amount", hole=0.45,
                                     title="Cơ cấu chi tiêu theo danh mục"), use_container_width=True)
        daily = dm.groupby(["date", "type"], as_index=False)["amount"].sum()
        right.plotly_chart(px.line(daily, x="date", y="amount", color="type", markers=True,
                                   title="Thu chi theo ngày"), use_container_width=True)

    if not df.empty:
        df["month"] = df["date"].astype(str).str[:7]
        trend = df[df["type"] == "Chi"].groupby("month", as_index=False)["amount"].sum().tail(12)
        if not trend.empty:
            st.plotly_chart(px.bar(trend, x="month", y="amount", title="Xu hướng chi tiêu 12 tháng gần nhất",
                                   labels={"month": "Tháng", "amount": "Chi tiêu (₫)"}), use_container_width=True)
        budgets = get_budgets(db, month)
        if not budgets.empty:
            st.subheader("Tiến độ ngân sách")
            for _, row in budgets.iterrows():
                spent = dm.loc[(dm["type"] == "Chi") & (dm["category"] == row["category"]), "amount"].sum()
                ratio = min(spent / row["amount"], 1.0) if row["amount"] else 0
                st.write(f"{row['category']}: {fmt(spent)} / {fmt(row['amount'])}")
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
                    st.error("Tên danh mục không được để trống.")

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
                add_cat(db, cat, typ)
                save_tx(db, day, typ, cat, amt, note, "Nhập tay")
                st.session_state.tx_n = n + 1  # đổi key để xóa trắng các ô
                st.rerun()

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
        st.dataframe(view[["id", "date", "type", "category", "amount", "note", "source"]],
                     use_container_width=True, hide_index=True)
        ids = view["id"].tolist()
        if ids:
            with st.expander("Sửa hoặc xóa giao dịch"):
                tid = st.selectbox("Chọn mã giao dịch", ids)
                row = view[view["id"] == tid].iloc[0]
                a, b, c = st.columns(3)
                et = a.selectbox("Loại", ["Chi", "Thu"], index=["Chi", "Thu"].index(row["type"]),
                                 key=f"et_{tid}")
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
                        st.error("Số tiền phải lớn hơn 0.")
                    else:
                        add_cat(db, ec, et)
                        update_tx(db, tid, ed, et, ec, ea, en)
                        st.session_state.pop(f"amt_edit_{tid}", None)
                        st.rerun()
                if delete:
                    del_tx(db, tid)
                    st.session_state.pop(f"amt_edit_{tid}", None)
                    st.rerun()
    else:
        st.info("Chưa có giao dịch.")

with tab3:
    st.subheader("Ngân sách theo danh mục")
    cats = get_data(db, "category", "Chi")
    if not cats:
        st.info("Thêm danh mục chi tiêu trước khi lập ngân sách.")
    else:
            bn = st.session_state.get("bud_n", 0)
            a, b, c = st.columns(3)
            bc = a.selectbox("Danh mục", cats, key=f"bc_{bn}")
            bm = b.text_input("Tháng (YYYY-MM)", month_now, key=f"bm_{bn}")
            ba = money_input("Ngân sách (₫)", f"ba_{bn}", container=c)
            if st.button("Lưu ngân sách"):
                try:
                    date.fromisoformat(bm + "-01")
                    if ba <= 0:
                        st.error("Ngân sách phải lớn hơn 0.")
                    else:
                        save_budget(db, bm, bc, ba)
                        st.session_state.bud_n = bn + 1
                        st.rerun()
                except ValueError:
                    st.error("Tháng phải có dạng YYYY-MM.")
    budgets = get_budgets(db, month)
    if not budgets.empty:
        dm = df[(df["date"].astype(str).str[:7] == month) & (df["type"] == "Chi")] if not df.empty else df
        for _, row in budgets.iterrows():
            spent = dm.loc[dm["category"] == row["category"], "amount"].sum() if not dm.empty else 0
            ratio = spent / row["amount"]
            st.write(f"**{row['category']}** — đã chi {fmt(spent)} / {fmt(row['amount'])} ({ratio:.0%})")
            st.progress(min(ratio, 1.0))
            if ratio > 1:
                st.warning(f"Đã vượt ngân sách {fmt(spent - row['amount'])}.")
        bc_del = st.selectbox("Xóa ngân sách", budgets["category"].tolist())
        if st.button("Xóa ngân sách đã chọn"):
            del_budget(db, month, bc_del)
            st.rerun()
    else:
        st.info("Chưa lập ngân sách cho tháng này.")

with tab4:
    st.subheader("Nhập dữ liệu CSV")
    st.write("Dữ liệu đến từ giao dịch bạn tự ghi nhận hoặc sao kê cá nhân do bạn tải lên. Ứng dụng không tự gửi dữ liệu ra ngoài.")
    st.download_button("Tải CSV mẫu", csv_mau(), "giao_dich_mau.csv", "text/csv")
    file = st.file_uploader("Chọn CSV (UTF-8)", type="csv")
    if file:
        try:
            raw = pd.read_csv(file)
            clean, bad = clean_csv(raw)
            st.write(f"Đọc được {len(clean)} giao dịch hợp lệ; loại {bad} dòng lỗi.")
            st.dataframe(clean, use_container_width=True, hide_index=True)
            if st.button("Nhập các dòng hợp lệ", disabled=clean.empty):
                for _, r in clean.iterrows():
                    add_cat(db, r["category"], r["type"])
                    save_tx(db, r["date"], r["type"], r["category"], r["amount"], r["note"], file.name)
                st.success(f"Đã nhập {len(clean)} giao dịch.")
                st.rerun()
        except Exception as e:
            st.error(f"Không đọc được CSV: {e}. Cần các cột date,type,category,amount,note.")

    if not df.empty:
        st.download_button("Xuất toàn bộ giao dịch", df.to_csv(index=False).encode("utf-8-sig"),
                           "giao_dich.csv", "text/csv")
    st.caption("Xử lý dữ liệu: pandas chuẩn hóa ngày, loại giao dịch và số tiền; dữ liệu được tổng hợp theo tháng, ngày và danh mục.")
